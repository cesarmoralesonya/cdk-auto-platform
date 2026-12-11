"""Options that let DomainEvents reproduce an existing deployment (change add-domain-events-adoption-options)."""

import copy
import json
from pathlib import Path

import pytest
from aws_cdk import Duration
from aws_cdk import aws_kms as kms
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Template

from cdk_auto_platform.models.events.consumer_spec import ConsumerIds
from cdk_auto_platform.packages.domain_events import DomainEvents
from tests.domain_events.test_domain_events import (
    ADOPTER_IDS,
    ATTRIBUTE,
    DeadLetterAlarmSpec,
    build,
    consumer,
    function,
    new_stack,
    queues,
    template,
)

# What a product without the hardening policies pins: no dead letter queue policy id exists to pin.
WAIVED_IDS = ConsumerIds(**{**ADOPTER_IDS.__dict__, "dead_letter_queue_policy": None})
BASELINE = Path(__file__).parent.parent / "snapshots" / "domain_events_2_4_0.json"


def consumerless(stack, **kwargs) -> DomainEvents:
    return DomainEvents(
        stack, "Events", topic_name="orders", event_type_attribute=ATTRIBUTE, consumers=[], allow_no_consumers=True, **kwargs
    )


def statements(t: Template, kind: str) -> list:
    return [s for p in t.find_resources(kind).values() for s in p["Properties"]["PolicyDocument"]["Statement"]]


# Requirement: A topic may have no consumer


def test_a_topic_with_no_consumer_has_the_topic_and_no_queue():
    stack = new_stack()
    events = consumerless(stack)
    t = template(stack)
    t.resource_count_is("AWS::SNS::Topic", 1)
    t.resource_count_is("AWS::SQS::Queue", 0)
    t.resource_count_is("AWS::SNS::Subscription", 0)
    t.resource_count_is("AWS::SQS::QueuePolicy", 0)
    t.resource_count_is("AWS::Lambda::EventSourceMapping", 0)
    assert events.queues == {} and events.dead_letter_queues == {}


def test_a_topic_with_no_consumer_still_grants_nothing_to_publish_and_keeps_the_tls_policy():
    stack = new_stack()
    consumerless(stack)
    found = statements(template(stack), "AWS::SNS::TopicPolicy")
    assert found and all(s["Effect"] == "Deny" for s in found)


def test_an_empty_consumer_list_is_still_refused_unless_the_option_is_set():
    with pytest.raises(ValueError, match="consumer"):
        DomainEvents(new_stack(), "A", topic_name="t", event_type_attribute=ATTRIBUTE, consumers=[])
    with pytest.raises(ValueError, match="consumer"):
        DomainEvents(new_stack(), "A", topic_name="t", event_type_attribute=ATTRIBUTE, consumers=[], allow_no_consumers=False)


def test_the_no_consumer_option_must_be_a_boolean():
    with pytest.raises(ValueError, match="allow_no_consumers"):
        DomainEvents(new_stack(), "A", event_type_attribute=ATTRIBUTE, consumers=[], allow_no_consumers="yes")


def test_the_option_does_not_relax_the_other_checks():
    with pytest.raises(ValueError, match="event_type_attribute"):
        DomainEvents(new_stack(), "A", event_type_attribute=" ", consumers=[], allow_no_consumers=True)
    with pytest.raises(ValueError, match="Duplicate"):
        DomainEvents(
            new_stack(), "B", event_type_attribute=ATTRIBUTE, consumers=[consumer("a"), consumer("a")], allow_no_consumers=True
        )


def test_connecting_a_function_to_a_consumerless_topic_names_the_unknown_consumer():
    stack = new_stack()
    events = consumerless(stack)
    with pytest.raises(ValueError, match="unknown"):
        events.connect("billing", function(stack))


def test_the_option_with_consumers_changes_nothing():
    plain, with_option = new_stack(), new_stack()
    build(plain)
    build(with_option, allow_no_consumers=True)
    assert template(plain).to_json() == template(with_option).to_json()


# Requirement: Display name and batching window are options


def test_the_reproduced_display_name_and_window_reach_the_template():
    stack = new_stack()
    build(stack, consumer(function=function(stack), max_batching_window=5), display_name="iam domain events")
    t = template(stack)
    t.has_resource_properties("AWS::SNS::Topic", {"DisplayName": "iam domain events"})
    t.has_resource_properties("AWS::Lambda::EventSourceMapping", {"MaximumBatchingWindowInSeconds": 5})


def test_display_name_and_window_are_absent_by_default():
    stack = new_stack()
    build(stack, consumer(function=function(stack)))
    t = template(stack)
    assert "DisplayName" not in next(iter(t.find_resources("AWS::SNS::Topic").values()))["Properties"]
    assert "MaximumBatchingWindowInSeconds" not in next(iter(t.find_resources("AWS::Lambda::EventSourceMapping").values()))["Properties"]


@pytest.mark.parametrize("window", [0, 1, 300])
def test_the_window_accepts_zero_to_three_hundred_seconds(window):
    stack = new_stack()
    build(stack, consumer(function=function(stack), max_batching_window=window))
    template(stack).has_resource_properties("AWS::Lambda::EventSourceMapping", {"MaximumBatchingWindowInSeconds": window})


@pytest.mark.parametrize("window", [301, 1000, -1, 5.5, "5", True])
def test_a_window_out_of_range_or_not_an_integer_names_the_field(window):
    with pytest.raises(ValueError, match="max_batching_window"):
        consumer(max_batching_window=window)


@pytest.mark.parametrize("bad", ["", "   ", 5])
def test_a_blank_or_non_string_display_name_is_refused(bad):
    with pytest.raises(ValueError, match="display_name"):
        build(new_stack(), display_name=bad)


def test_a_window_without_a_function_is_kept_for_connect_later():
    stack = new_stack()
    events = build(stack, consumer(max_batching_window=7))
    events.connect("billing", function(stack))
    template(stack).has_resource_properties("AWS::Lambda::EventSourceMapping", {"MaximumBatchingWindowInSeconds": 7})


# Requirement: A subscription depends on its queue policy


def depends_on(t: Template, logical_id: str) -> list:
    value = t.find_resources("AWS::SNS::Subscription")[logical_id].get("DependsOn", [])
    return [value] if isinstance(value, str) else list(value)


def test_the_subscription_depends_on_its_queue_policy_with_pinned_ids():
    stack = new_stack()
    build(stack, consumer(ids=ADOPTER_IDS))
    assert depends_on(template(stack), "BillingSubscription") == ["BillingQueuePolicy"]


def test_each_subscription_depends_on_its_own_queue_policy_only():
    stack = new_stack()
    build(stack, consumer("billing"), consumer("shipping", event_types=("s",)))
    t = template(stack)
    policies = t.find_resources("AWS::SQS::QueuePolicy")
    subscriptions = t.find_resources("AWS::SNS::Subscription")
    assert len(subscriptions) == 2
    seen = set()
    for logical_id, sub in subscriptions.items():
        deps = depends_on(t, logical_id)
        assert len(deps) == 1 and deps[0] in policies
        queue_ref = sub["Properties"]["Endpoint"]["Fn::GetAtt"][0]
        assert policies[deps[0]]["Properties"]["Queues"] == [{"Ref": queue_ref}]
        seen.add(deps[0])
    assert len(seen) == 2


def test_the_dependency_also_exists_when_hardening_is_waived():
    stack = new_stack()
    build(stack, consumer(ids=WAIVED_IDS), tls_only_policies=False, sqs_managed_encryption=False)
    assert depends_on(template(stack), "BillingSubscription") == ["BillingQueuePolicy"]


# Requirement: Hardening is on by default and can be waived by name


def without_subscription_dependency(resources: dict) -> dict:
    out = copy.deepcopy(resources)
    for resource in out.values():
        if resource["Type"] == "AWS::SNS::Subscription":
            resource.pop("DependsOn", None)
    return out


def adopter_fixture(**kwargs) -> dict:
    stack = new_stack()
    key = kms.Key(stack, "Key")
    ops = sns.Topic(stack, "Ops")
    build(
        stack,
        consumer(function=function(stack), ids=ADOPTER_IDS, encryption_key=key),
        consumer("shipping", event_types=("order.shipped",), max_receive_count=3, batch_size=1),
        topic_logical_id="OrdersTopic",
        dead_letter_alarm=DeadLetterAlarmSpec(alarm_topic=ops),
        **kwargs,
    )
    return template(stack).to_json()["Resources"]


def test_the_default_template_equals_2_4_0_apart_from_the_subscription_dependency():
    baseline = json.loads(BASELINE.read_text())
    actual = adopter_fixture()
    assert without_subscription_dependency(actual) == baseline
    changed = {k for k, v in actual.items() if v != baseline[k]}
    assert changed == {"BillingSubscription", next(k for k in actual if k != "BillingSubscription" and actual[k]["Type"] == "AWS::SNS::Subscription")}


def test_passing_the_flags_as_true_equals_passing_nothing():
    assert adopter_fixture(tls_only_policies=True, sqs_managed_encryption=True) == adopter_fixture()


def test_both_flags_false_removes_every_policy_that_only_hardening_adds():
    stack = new_stack()
    build(stack, consumer(ids=WAIVED_IDS), topic_logical_id="OrdersTopic", tls_only_policies=False, sqs_managed_encryption=False)
    t = template(stack)
    t.resource_count_is("AWS::SNS::TopicPolicy", 0)
    assert set(t.find_resources("AWS::SQS::QueuePolicy")) == {"BillingQueuePolicy"}
    assert all("SqsManagedSseEnabled" not in q["Properties"] for q in queues(t).values())
    assert all("KmsMasterKeyId" not in q["Properties"] for q in queues(t).values())
    assert "SecureTransport" not in json.dumps(t.to_json())


def test_the_queue_policy_still_lets_only_this_topic_send_when_waived():
    stack = new_stack()
    build(stack, consumer(), tls_only_policies=False, sqs_managed_encryption=False)
    found = statements(template(stack), "AWS::SQS::QueuePolicy")
    assert len(found) == 1 and found[0]["Effect"] == "Allow" and found[0]["Action"] == "sqs:SendMessage"


def test_tls_flag_alone_keeps_encryption():
    stack = new_stack()
    build(stack, tls_only_policies=False)
    t = template(stack)
    t.resource_count_is("AWS::SNS::TopicPolicy", 0)
    assert all(q["Properties"]["SqsManagedSseEnabled"] is True for q in queues(t).values())
    assert len(t.find_resources("AWS::SQS::QueuePolicy")) == 1


def test_encryption_flag_alone_keeps_the_tls_only_policies():
    stack = new_stack()
    build(stack, sqs_managed_encryption=False)
    t = template(stack)
    t.resource_count_is("AWS::SNS::TopicPolicy", 1)
    assert len(t.find_resources("AWS::SQS::QueuePolicy")) == 2
    assert all("SqsManagedSseEnabled" not in q["Properties"] for q in queues(t).values())


def test_a_given_kms_key_still_encrypts_when_the_managed_encryption_flag_is_false():
    stack = new_stack()
    build(stack, consumer(encryption_key=kms.Key(stack, "Key")), sqs_managed_encryption=False)
    assert all("KmsMasterKeyId" in q["Properties"] for q in queues(template(stack)).values())


def test_a_dead_letter_policy_id_without_a_dead_letter_policy_is_refused_naming_the_field():
    with pytest.raises(ValueError, match="dead_letter_queue_policy"):
        build(new_stack(), consumer(ids=ADOPTER_IDS), tls_only_policies=False)


@pytest.mark.parametrize("flag", ["tls_only_policies", "sqs_managed_encryption"])
@pytest.mark.parametrize("bad", [None, 0, "false"])
def test_the_flags_must_be_booleans(flag, bad):
    with pytest.raises(ValueError, match=flag):
        build(new_stack(), **{flag: bad})


def test_the_consumerless_topic_honours_the_tls_flag():
    stack = new_stack()
    consumerless(stack, tls_only_policies=False)
    template(stack).resource_count_is("AWS::SNS::TopicPolicy", 0)


# Decision E7: the poller grant stays the narrow one, whatever the options


@pytest.mark.parametrize("kwargs", [{}, {"tls_only_policies": False, "sqs_managed_encryption": False}])
def test_the_poller_grant_is_receive_delete_and_attributes_only(kwargs):
    stack = new_stack()
    build(stack, consumer(function=function(stack), max_batching_window=5), **kwargs)
    actions = set()
    for s in statements(template(stack), "AWS::IAM::Policy"):
        actions.update(s["Action"] if isinstance(s["Action"], list) else [s["Action"]])
    assert {a for a in actions if a.startswith("sqs:")} == {"sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"}
    assert not {a for a in actions if a.startswith("sns:")}


def test_the_pinned_snapshot_differs_from_the_2_4_0_baseline_only_by_the_subscription_dependency():
    live = json.loads((BASELINE.parent / "domain_events.json").read_text())
    assert without_subscription_dependency(live) == json.loads(BASELINE.read_text())
    assert any("DependsOn" in r for r in live.values() if r["Type"] == "AWS::SNS::Subscription")
