"""Construct path, stated construct ids and poller grant of DomainEvents (change add-domain-events-construct-path)."""

import copy
import json
from pathlib import Path

import pytest
from aws_cdk import Stack
from aws_cdk import aws_kms as kms
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sqs as sqs
from aws_cdk.assertions import Template
from constructs import Construct

from cdk_auto_platform.models.events.consumer_spec import ConsumerConstructIds, ConsumerIds, ConsumerSpec
from cdk_auto_platform.packages.domain_events import DomainEvents, DomainEventsConstructPath, DomainEventsPollerGrant
from tests.domain_events.path_fixtures import PATH_KEY, default_fixture, default_templates, path_stack
from tests.domain_events.test_domain_events import ATTRIBUTE, consumer, function

SNAPSHOT = Path(__file__).parent.parent / "snapshots" / "domain_events_2_5_0_paths.json"
HAND = "hand_built"
FULL_IDS = ConsumerIds(
    queue="BQ", dead_letter_queue="BD", subscription="BS", queue_policy="BQP", dead_letter_queue_policy="BDP",
    event_source_mapping="BM",
)
WAIVED = ConsumerIds(queue="BQ", dead_letter_queue="BD", subscription="BS", queue_policy="BQP", event_source_mapping="BM")


def resources(stack: Stack) -> dict:
    return Template.from_stack(stack).to_json()["Resources"]


def paths(stack: Stack) -> dict:
    """Reported path of every resource of the stack: {logical id: path}."""
    return {k: v["Metadata"][PATH_KEY] for k, v in resources(stack).items() if "Metadata" in v}


def reported(stack: Stack, kind: str) -> list:
    return sorted(v["Metadata"][PATH_KEY] for v in resources(stack).values() if v["Type"] == kind)


def without_metadata(items: dict) -> dict:
    out = copy.deepcopy(items)
    for resource in out.values():
        resource.pop("Metadata", None)
    return out


def events(stack: Stack, *consumers: ConsumerSpec, construct_id: str = "Events", **kwargs) -> DomainEvents:
    return DomainEvents(
        stack, construct_id, topic_name="orders", event_type_attribute=ATTRIBUTE,
        consumers=list(consumers) or [consumer("orders")], **kwargs,
    )


# Requirement: The default layout is the 2.5.0 one


def test_the_default_template_equals_the_2_5_0_snapshot_path_metadata_included():
    assert json.loads(SNAPSHOT.read_text()) == json.loads(json.dumps(default_templates()))


def test_the_topic_is_at_its_nested_path_by_default():
    stack = path_stack()
    events(stack)
    assert reported(stack, "AWS::SNS::Topic") == ["S/Events/Topic/Resource"]


def test_naming_the_defaults_equals_passing_nothing():
    plain, named = path_stack(), path_stack()
    default_fixture(plain)
    default_fixture(named, construct_path="nested", poller_grant="narrow")
    assert resources(plain) == resources(named)


def test_the_enum_values_equal_the_strings():
    plain, named = path_stack(), path_stack()
    default_fixture(plain)
    default_fixture(named, construct_path=DomainEventsConstructPath.NESTED, poller_grant=DomainEventsPollerGrant.NARROW)
    assert resources(plain) == resources(named)


# Requirement: The hand built construct path can be restored


def test_paths_of_one_consumer_lose_the_id_level():
    stack = path_stack()
    events(stack, construct_path=HAND)
    assert reported(stack, "AWS::SNS::Topic") == ["S/Topic/Resource"]
    assert reported(stack, "AWS::SQS::Queue") == ["S/ordersDeadLetterQueue/Resource", "S/ordersQueue/Resource"]
    assert reported(stack, "AWS::SQS::QueuePolicy") == [
        "S/ordersDeadLetterQueue/Policy/Resource", "S/ordersQueue/Policy/Resource"
    ]
    assert reported(stack, "AWS::SNS::Subscription") == ["S/ordersQueue/Subscription/Resource"]


def test_the_alarm_and_the_topic_policy_follow():
    from cdk_auto_platform.models.events.consumer_spec import DeadLetterAlarmSpec

    stack = path_stack()
    events(stack, construct_path=HAND, dead_letter_alarm=DeadLetterAlarmSpec(), tls_only_policies=True)
    assert reported(stack, "AWS::CloudWatch::Alarm") == ["S/ordersDeadLetterDepthAlarm/Resource"]
    assert reported(stack, "AWS::SNS::TopicPolicy") == ["S/Topic/Policy/Resource"]


def test_a_resource_added_later_is_rewritten_too():
    stack = path_stack()
    made = events(stack, construct_path=HAND)
    queue = made.queues["orders"]
    sqs.CfnQueuePolicy(queue, "Extra", queues=[queue.queue_url], policy_document={"Statement": []})
    assert "S/ordersQueue/Extra" in reported(stack, "AWS::SQS::QueuePolicy")


def test_the_id_default_is_removed_like_any_other():
    stack = path_stack()
    events(stack, construct_id="Default", construct_path=HAND)
    assert reported(stack, "AWS::SNS::Topic") == ["S/Topic/Resource"]


def test_a_nested_scope_keeps_its_own_levels():
    stack = path_stack()
    events(Construct(stack, "Tier"), construct_path=HAND)
    assert reported(stack, "AWS::SNS::Topic") == ["S/Tier/Topic/Resource"]


def test_no_path_metadata_means_none_is_added():
    plain, hand = path_stack(enabled=False), path_stack(enabled=False)
    default_fixture(plain)
    default_fixture(hand, construct_path=HAND)
    assert resources(plain) == resources(hand)
    assert all("Metadata" not in r for r in resources(hand).values())


# Requirement: The adopter can state the construct ids of a deployed layout


def stated(name: str = "communications-auth-consumes-iam") -> ConsumerSpec:
    return consumer(
        name,
        ids=WAIVED,
        construct_ids=ConsumerConstructIds(
            queue=f"{name}-queue", dead_letter_queue=f"{name}-dlq", subscription="iamtopicuniqueid",
            event_source_mapping="SqsEventSource:abc",
        ),
        function=None,
    )


def test_a_measured_product_layout():
    stack = path_stack()
    DomainEvents(
        stack, "iam-events", topic_name="iam", event_type_attribute=ATTRIBUTE, consumers=[stated()],
        topic_construct_id="iam-topic", topic_logical_id="IamTopic", tls_only_policies=False, construct_path=HAND,
    )
    assert reported(stack, "AWS::SNS::Topic") == ["S/iam-topic/Resource"]
    assert reported(stack, "AWS::SQS::Queue") == [
        "S/communications-auth-consumes-iam-dlq/Resource", "S/communications-auth-consumes-iam-queue/Resource"
    ]
    assert reported(stack, "AWS::SQS::QueuePolicy") == ["S/communications-auth-consumes-iam-queue/Policy/Resource"]
    assert reported(stack, "AWS::SNS::Subscription") == ["S/communications-auth-consumes-iam-queue/iamtopicuniqueid/Resource"]


def test_the_stated_ids_work_without_hand_built_too():
    stack = path_stack()
    DomainEvents(
        stack, "iam-events", topic_name="iam", event_type_attribute=ATTRIBUTE, consumers=[stated()],
        topic_construct_id="iam-topic", topic_logical_id="IamTopic", tls_only_policies=False,
    )
    assert reported(stack, "AWS::SNS::Topic") == ["S/iam-events/iam-topic/Resource"]


def test_the_mapping_id_is_stated_and_defaults_to_the_2_5_0_one():
    stack = path_stack()
    fn, other = function(stack, "Fn"), function(stack, "Other")
    events(
        stack,
        consumer("orders", ids=FULL_IDS, construct_ids=ConsumerConstructIds(event_source_mapping="SqsEventSource:abc"), function=fn),
        consumer("plain", function=other, event_types=("p",)),
    )
    found = reported(stack, "AWS::Lambda::EventSourceMapping")
    assert found == ["S/Fn/SqsEventSource:abc/Resource", "S/Other/plainMapping/Resource"]


def test_the_default_construct_ids_are_the_2_5_0_ones():
    ids = ConsumerConstructIds()
    assert (ids.queue, ids.dead_letter_queue, ids.subscription, ids.event_source_mapping) == (None, None, None, None)


@pytest.mark.parametrize(
    "construct_ids, ids, missing",
    [
        (ConsumerConstructIds(queue="x-queue"), ConsumerIds(queue_policy="P", subscription="S"), "ids.queue"),
        (ConsumerConstructIds(queue="x-queue"), ConsumerIds(queue="Q", subscription="S"), "ids.queue_policy"),
        (ConsumerConstructIds(queue="x-queue"), ConsumerIds(queue="Q", queue_policy="P"), "ids.subscription"),
        (ConsumerConstructIds(dead_letter_queue="x-dlq"), ConsumerIds(), "ids.dead_letter_queue"),
        (ConsumerConstructIds(subscription="x"), ConsumerIds(), "ids.subscription"),
        (ConsumerConstructIds(event_source_mapping="x"), ConsumerIds(), "ids.event_source_mapping"),
    ],
)
def test_a_construct_id_without_its_pin_is_refused_naming_the_pin(construct_ids, ids, missing):
    with pytest.raises(ValueError) as err:
        consumer(construct_ids=construct_ids, ids=ids)
    assert missing in str(err.value)


def test_a_dead_letter_queue_id_needs_the_policy_pin_while_the_tls_policy_exists():
    spec = consumer(
        construct_ids=ConsumerConstructIds(dead_letter_queue="x-dlq"), ids=ConsumerIds(dead_letter_queue="D")
    )
    with pytest.raises(ValueError, match="ids.dead_letter_queue_policy"):
        events(path_stack(), spec)
    events(path_stack(), spec, tls_only_policies=False)


def test_a_topic_id_needs_the_topic_pin():
    with pytest.raises(ValueError, match="topic_logical_id"):
        events(path_stack(), topic_construct_id="x-topic", tls_only_policies=False)


def test_a_topic_id_with_the_topic_policy_is_refused():
    with pytest.raises(ValueError, match="tls_only_policies"):
        events(path_stack(), topic_construct_id="x-topic", topic_logical_id="T")


@pytest.mark.parametrize("bad", ["", "  ", "a/b", " a", 3])
def test_a_blank_or_path_like_construct_id_is_refused(bad):
    with pytest.raises(ValueError, match="queue"):
        consumer(construct_ids=ConsumerConstructIds(queue=bad), ids=FULL_IDS)
    with pytest.raises(ValueError, match="topic_construct_id"):
        events(path_stack(), topic_construct_id=bad, topic_logical_id="T", tls_only_policies=False)


def test_construct_ids_must_be_the_dataclass():
    with pytest.raises(ValueError, match="construct_ids"):
        consumer(construct_ids={"queue": "x"})


def test_two_consumers_cannot_state_the_same_queue_or_dead_letter_queue_id():
    one = consumer("one", ids=FULL_IDS, construct_ids=ConsumerConstructIds(queue="same", subscription="a", dead_letter_queue="d1"))
    two = consumer("two", ids=FULL_IDS, construct_ids=ConsumerConstructIds(queue="same", subscription="b", dead_letter_queue="d2"), event_types=("t",))
    with pytest.raises(ValueError, match="same"):
        events(path_stack(), one, two, tls_only_policies=False)
    three = consumer("three", ids=FULL_IDS, construct_ids=ConsumerConstructIds(dead_letter_queue="d1", subscription="c"), event_types=("u",))
    with pytest.raises(ValueError, match="d1"):
        events(path_stack(), one, three, tls_only_policies=False)


def test_a_stated_id_equal_to_another_default_id_is_refused():
    one = consumer("one", ids=FULL_IDS, construct_ids=ConsumerConstructIds(queue="twoQueue", subscription="a"))
    two = consumer("two", event_types=("t",))
    with pytest.raises(ValueError, match="twoQueue"):
        events(path_stack(), one, two, tls_only_policies=False)


def test_a_mapping_id_already_on_the_function_is_refused_naming_it():
    stack = path_stack()
    fn = function(stack)
    made = events(stack, consumer("a", ids=FULL_IDS, construct_ids=ConsumerConstructIds(event_source_mapping="M")), consumer("b", event_types=("b",)))
    made.connect("a", fn)
    with pytest.raises(ValueError, match="M"):
        DomainEvents(
            stack, "Other", topic_name="o", event_type_attribute=ATTRIBUTE,
            consumers=[consumer("c", ids=FULL_IDS, construct_ids=ConsumerConstructIds(event_source_mapping="M"))],
        ).connect("c", fn)


# Requirement: The option never changes a logical id, a property or a grant


def test_logical_ids_and_properties_are_equal_with_and_without_the_option():
    plain, hand = path_stack(), path_stack()
    default_fixture(plain)
    default_fixture(hand, construct_path=HAND)
    assert set(resources(plain)) == set(resources(hand))
    assert without_metadata(resources(plain)) == without_metadata(resources(hand))


def test_unpinned_logical_ids_are_equal_with_and_without_the_option():
    plain, hand = path_stack(), path_stack()
    events(plain, consumer("a", function=function(plain)))
    events(hand, consumer("a", function=function(hand)), construct_path=HAND)
    assert resources(plain).keys() == resources(hand).keys()
    assert without_metadata(resources(plain)) == without_metadata(resources(hand))


def test_pinned_ids_survive_stated_construct_ids():
    stack = path_stack()
    DomainEvents(
        stack, "iam-events", topic_name="iam", event_type_attribute=ATTRIBUTE, consumers=[stated()],
        topic_construct_id="iam-topic", topic_logical_id="IamTopic", tls_only_policies=False, construct_path=HAND,
    )
    assert set(resources(stack)) == {"IamTopic", "BQ", "BD", "BS", "BQP"}


def test_the_difference_with_the_option_is_only_the_path_metadata():
    plain, hand = path_stack(), path_stack()
    default_fixture(plain)
    default_fixture(hand, construct_path=HAND)
    assert resources(plain) != resources(hand)
    assert without_metadata(resources(plain)) == without_metadata(resources(hand))


# Requirement: An unknown or colliding path configuration fails closed


@pytest.mark.parametrize("bad", ["flat", "", None, 3, "Nested", ["nested"]])
def test_an_unknown_construct_path_raises_naming_it_and_both_values(bad):
    with pytest.raises(ValueError) as err:
        events(path_stack(), construct_path=bad)
    text = str(err.value)
    assert "construct_path" in text and "nested" in text and "hand_built" in text


def test_a_sibling_owning_a_reported_path_fails_synth_naming_the_path_and_the_way_out():
    stack = path_stack()
    events(stack, construct_path=HAND)
    sns.Topic(stack, "Topic")
    with pytest.raises(Exception) as err:
        resources(stack)
    text = str(err.value)
    assert "S/Topic/Resource" in text and "nested" in text and "rename" in text.lower()


def test_a_sibling_collision_does_not_fail_with_the_default_layout():
    stack = path_stack()
    events(stack)
    sns.Topic(stack, "Topic")
    resources(stack)


def test_two_instances_reporting_one_path_fail_synth_naming_both_ids_and_the_path():
    stack = path_stack()
    events(stack, construct_id="First", construct_path=HAND)
    events(stack, construct_id="Second", construct_path=HAND)
    with pytest.raises(Exception) as err:
        resources(stack)
    text = str(err.value)
    assert "First" in text and "Second" in text and "S/Topic/Resource" in text


def test_a_nested_and_a_hand_built_instance_do_not_collide():
    stack = path_stack()
    events(stack, construct_id="First", construct_path=HAND)
    events(stack, construct_id="Second")
    resources(stack)


def pinned(domain: str) -> ConsumerIds:
    tag = domain.title()
    return ConsumerIds(
        queue=f"{tag}Q", dead_letter_queue=f"{tag}D", subscription=f"{tag}S", queue_policy=f"{tag}QP", event_source_mapping=f"{tag}M"
    )


def four_instances(**overrides) -> Stack:
    stack = path_stack()
    for domain in ("estate", "iam", "billing", "search"):
        DomainEvents(
            stack, f"{domain}-events", topic_name=domain, event_type_attribute=ATTRIBUTE,
            consumers=[consumer(f"x-consumes-{domain}", ids=pinned(domain), construct_ids=ConsumerConstructIds(
                queue=f"x-consumes-{domain}-queue", dead_letter_queue=f"x-consumes-{domain}-dlq", subscription="s",
            ))],
            topic_construct_id=f"{domain}-topic", topic_logical_id=f"{domain.title()}Topic", tls_only_policies=False,
            construct_path=HAND, **overrides,
        )
    return stack


def test_four_instances_with_distinct_ids_synthesise_with_distinct_paths():
    found = list(paths(four_instances()).values())
    assert len(found) == len(set(found)) and len(found) == 4 * 5


def test_the_collision_checks_stay_quiet_without_path_metadata():
    stack = path_stack(enabled=False)
    events(stack, construct_id="First", construct_path=HAND)
    events(stack, construct_id="Second", construct_path=HAND)
    resources(stack)


# Requirement: The poller grant is chosen by name


def statement_actions(stack: Stack, consumer_arn_part: str = "Queue") -> list:
    found = []
    for r in resources(stack).values():
        if r["Type"] == "AWS::IAM::Policy":
            found += [s for s in r["Properties"]["PolicyDocument"]["Statement"] if "sqs:ReceiveMessage" in s["Action"]]
    return found


def test_narrow_by_default_has_the_three_actions():
    stack = path_stack()
    events(stack, consumer("orders", function=function(stack)))
    (found,) = statement_actions(stack)
    assert sorted(found["Action"]) == ["sqs:DeleteMessage", "sqs:GetQueueAttributes", "sqs:ReceiveMessage"]


def reference_policy(with_key: bool) -> list:
    stack = path_stack()
    fn = function(stack)
    key = kms.Key(stack, "Key") if with_key else None
    queue = sqs.Queue(stack, "Q", **({"encryption": sqs.QueueEncryption.KMS, "encryption_master_key": key} if key else {}))
    queue.grant_consume_messages(fn)
    return normalise(stack, {"Q": "QUEUE", "Key": "KEY"})


def normalise(stack: Stack, names: dict) -> list:
    out = []
    for r in resources(stack).values():
        if r["Type"] == "AWS::IAM::Policy":
            out.append(_placeholders(r["Properties"]["PolicyDocument"]["Statement"], names))
    return out


def _placeholders(node, names: dict):
    """Replace the logical id inside every Fn::GetAtt by a name that does not depend on how the id was made."""
    if isinstance(node, dict):
        return {
            k: ([next(n for p, n in names.items() if v[0].startswith(p)), v[1]] if k == "Fn::GetAtt" else _placeholders(v, names))
            for k, v in node.items()
        }
    if isinstance(node, list):
        return [_placeholders(v, names) for v in node]
    return node


def library_policy(with_key: bool, grant) -> list:
    stack = path_stack()
    key = kms.Key(stack, "Key") if with_key else None
    ids = ConsumerIds(queue="Q", queue_policy="QP", dead_letter_queue="D", subscription="S", dead_letter_queue_policy="DP")
    events(stack, consumer("orders", function=function(stack), ids=ids, encryption_key=key), poller_grant=grant)
    return normalise(stack, {"Q": "QUEUE", "Key": "KEY"})


@pytest.mark.parametrize("with_key", [False, True])
def test_the_product_grant_equals_the_cdk_helper_with_the_same_actions_in_the_same_order(with_key):
    ours = library_policy(with_key, "cdk_consume_messages")
    reference = reference_policy(with_key)
    assert ours == reference


def test_the_wide_value_names_no_resource_other_than_the_queue():
    stack = path_stack()
    made = events(stack, consumer("orders", function=function(stack), ids=FULL_IDS), poller_grant="cdk_consume_messages")
    text = json.dumps(statement_actions(stack))
    assert "BD" not in text and "BQ" in text
    assert "ChangeMessageVisibility" in text and "GetQueueUrl" in text
    assert made.queues["orders"] is not None


def test_a_key_has_exactly_one_decrypt_statement_under_either_value():
    for grant in ("narrow", "cdk_consume_messages"):
        text = json.dumps(library_policy(True, grant))
        assert text.count("kms:Decrypt") == 1, grant


@pytest.mark.parametrize("bad", ["wide", "", None, 3])
def test_an_unknown_poller_grant_raises_naming_both_values(bad):
    with pytest.raises(ValueError) as err:
        events(path_stack(), poller_grant=bad)
    assert "poller_grant" in str(err.value) and "narrow" in str(err.value) and "cdk_consume_messages" in str(err.value)


@pytest.mark.parametrize("grant", ["narrow", "cdk_consume_messages"])
def test_no_value_reaches_the_dead_letter_queue(grant):
    stack = path_stack()
    events(stack, consumer("orders", function=function(stack), ids=FULL_IDS), poller_grant=grant)
    assert "BD" not in json.dumps(statement_actions(stack))


def test_the_default_grant_snapshot_is_untouched():
    assert json.loads(SNAPSHOT.read_text()) == json.loads(json.dumps(default_templates()))
