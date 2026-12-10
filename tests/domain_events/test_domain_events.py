import json

import pytest
from aws_cdk import App, Duration, Stack
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Match, Template

from cdk_auto_platform.models.events.consumer_spec import (
    ConsumerIds,
    ConsumerSpec,
    DeadLetterAlarmSpec,
)
from cdk_auto_platform.packages.domain_events import DomainEvents

ATTRIBUTE = "event_type"


def new_stack() -> Stack:
    return Stack(App(), "S")


def consumer(name: str = "billing", **overrides) -> ConsumerSpec:
    params = dict(
        name=name,
        event_types=("order.created", "order.paid"),
        max_receive_count=5,
        batch_size=10,
        visibility_timeout=Duration.seconds(180),
    )
    params.update(overrides)
    return ConsumerSpec(**params)


def build(stack: Stack, *consumers: ConsumerSpec, **kwargs) -> DomainEvents:
    return DomainEvents(
        stack,
        "Events",
        topic_name="orders",
        event_type_attribute=ATTRIBUTE,
        consumers=list(consumers) or [consumer()],
        **kwargs,
    )


def function(stack: Stack, name: str = "Handler", timeout: int = 30) -> lambda_.Function:
    return lambda_.Function(
        stack,
        name,
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c):\n    return None\n"),
        timeout=Duration.seconds(timeout),
    )


def template(stack: Stack) -> Template:
    return Template.from_stack(stack)


def queues(t: Template) -> dict:
    return t.find_resources("AWS::SQS::Queue")


def with_redrive(t: Template) -> dict:
    return {k: v for k, v in queues(t).items() if "RedrivePolicy" in v["Properties"]}


def without_redrive(t: Template) -> dict:
    return {k: v for k, v in queues(t).items() if "RedrivePolicy" not in v["Properties"]}


# Requirement: Every consumer queue has a dead letter queue


def test_missing_max_receive_count_raises():
    with pytest.raises(TypeError, match="max_receive_count"):
        ConsumerSpec(
            name="billing",
            event_types=("a",),
            batch_size=10,
            visibility_timeout=Duration.seconds(60),
        )


@pytest.mark.parametrize("bad", [None, 0, -1, 1.5, "5", True])
def test_invalid_max_receive_count_raises(bad):
    with pytest.raises(ValueError, match="max_receive_count"):
        consumer(max_receive_count=bad)


def test_complete_consumer_has_a_redrive_policy_to_its_dead_letter_queue():
    stack = new_stack()
    build(stack)
    t = template(stack)
    main, dead = with_redrive(t), without_redrive(t)
    assert len(main) == 1 and len(dead) == 1
    dlq_id = next(iter(dead))
    props = next(iter(main.values()))["Properties"]["RedrivePolicy"]
    assert props["maxReceiveCount"] == 5
    assert props["deadLetterTargetArn"] == {"Fn::GetAtt": [dlq_id, "Arn"]}


def test_every_consumer_gets_its_own_dead_letter_queue():
    stack = new_stack()
    build(stack, consumer("billing"), consumer("shipping", event_types=("order.shipped",)))
    t = template(stack)
    assert len(with_redrive(t)) == 2 and len(without_redrive(t)) == 2
    targets = {json.dumps(v["Properties"]["RedrivePolicy"]["deadLetterTargetArn"]) for v in with_redrive(t).values()}
    assert len(targets) == 2


def test_queue_settings_are_explicit():
    stack = new_stack()
    build(stack, consumer(retention=Duration.days(2), dead_letter_retention=Duration.days(10)))
    t = template(stack)
    main = next(iter(with_redrive(t).values()))["Properties"]
    dead = next(iter(without_redrive(t).values()))["Properties"]
    assert main["VisibilityTimeout"] == 180
    assert main["MessageRetentionPeriod"] == 2 * 86400
    assert dead["MessageRetentionPeriod"] == 10 * 86400


def test_retention_defaults_are_the_sqs_default_and_the_sqs_maximum():
    stack = new_stack()
    build(stack)
    t = template(stack)
    assert next(iter(with_redrive(t).values()))["Properties"]["MessageRetentionPeriod"] == 4 * 86400
    assert next(iter(without_redrive(t).values()))["Properties"]["MessageRetentionPeriod"] == 14 * 86400


@pytest.mark.parametrize(
    "overrides, match",
    [
        ({"retention": Duration.seconds(59)}, "retention"),
        ({"retention": Duration.days(15)}, "retention"),
        ({"dead_letter_retention": Duration.days(15)}, "dead_letter_retention"),
        ({"retention": Duration.days(5), "dead_letter_retention": Duration.days(4)}, "dead_letter_retention"),
        ({"visibility_timeout": Duration.hours(13)}, "visibility_timeout"),
        ({"visibility_timeout": Duration.seconds(0)}, "visibility_timeout"),
    ],
)
def test_out_of_range_durations_raise(overrides, match):
    with pytest.raises(ValueError, match=match):
        consumer(**overrides)


@pytest.mark.parametrize("bad", [0, 11, -1, None, True, "10"])
def test_batch_size_is_explicit_and_within_the_standard_queue_limit(bad):
    with pytest.raises(ValueError, match="batch_size"):
        consumer(batch_size=bad)


# Requirement: Queues are filtered by event type


def test_two_event_types_make_a_filter_policy_on_exactly_those_two():
    stack = new_stack()
    build(stack)
    t = template(stack)
    subs = t.find_resources("AWS::SNS::Subscription")
    assert len(subs) == 1
    props = next(iter(subs.values()))["Properties"]
    assert props["Protocol"] == "sqs"
    assert props["FilterPolicy"] == {ATTRIBUTE: ["order.created", "order.paid"]}
    assert props.get("FilterPolicyScope", "MessageAttributes") == "MessageAttributes"


def test_each_consumer_filters_only_its_own_types():
    stack = new_stack()
    build(stack, consumer("billing"), consumer("shipping", event_types=("order.shipped",)))
    policies = sorted(
        json.dumps(v["Properties"]["FilterPolicy"], sort_keys=True)
        for v in template(stack).find_resources("AWS::SNS::Subscription").values()
    )
    assert policies == sorted(
        [json.dumps({ATTRIBUTE: ["order.created", "order.paid"]}), json.dumps({ATTRIBUTE: ["order.shipped"]})]
    )


@pytest.mark.parametrize("bad", [(), ("a", "a"), ("a", ""), ("a", "  "), ("a", 3), "order.created"])
def test_invalid_event_types_raise(bad):
    with pytest.raises(ValueError, match="event_types"):
        consumer(event_types=bad)


def test_the_attribute_name_is_required_and_not_blank():
    stack = new_stack()
    with pytest.raises(TypeError, match="event_type_attribute"):
        DomainEvents(stack, "Events", topic_name="orders", consumers=[consumer()])
    with pytest.raises(ValueError, match="event_type_attribute"):
        DomainEvents(stack, "E2", topic_name="orders", event_type_attribute=" ", consumers=[consumer()])


def test_one_topic_is_created():
    stack = new_stack()
    build(stack)
    t = template(stack)
    t.resource_count_is("AWS::SNS::Topic", 1)
    t.has_resource_properties("AWS::SNS::Topic", {"TopicName": "orders"})


def test_no_consumers_or_duplicate_names_raise():
    stack = new_stack()
    with pytest.raises(ValueError, match="consumer"):
        DomainEvents(stack, "A", topic_name="t", event_type_attribute=ATTRIBUTE, consumers=[])
    with pytest.raises(ValueError, match="Duplicate"):
        build(stack, consumer("billing"), consumer("billing"))


# Requirement: Queues are encrypted


def test_default_encryption_is_the_sqs_managed_key_on_both_queues():
    stack = new_stack()
    build(stack)
    for q in queues(template(stack)).values():
        assert q["Properties"]["SqsManagedSseEnabled"] is True
        assert "KmsMasterKeyId" not in q["Properties"]


def test_a_given_key_encrypts_both_queues_and_the_function_may_only_decrypt():
    stack = new_stack()
    key = kms.Key(stack, "Key")
    fn = function(stack)
    build(stack, consumer(encryption_key=key, function=fn))
    t = template(stack)
    for q in queues(t).values():
        assert "KmsMasterKeyId" in q["Properties"]
        assert q["Properties"].get("SqsManagedSseEnabled") in (None, False)
    assert {"kms:Decrypt"} == {a for a in function_actions(t) if a.startswith("kms:")}


def test_package_level_key_is_the_default_and_a_consumer_key_wins():
    stack = new_stack()
    default_key, own_key = kms.Key(stack, "Default"), kms.Key(stack, "Own")
    build(stack, consumer("billing"), consumer("shipping", event_types=("s",), encryption_key=own_key),
          encryption_key=default_key)
    t = template(stack)
    used = {json.dumps(q["Properties"]["KmsMasterKeyId"], sort_keys=True) for q in queues(t).values()}
    assert len(used) == 2


def test_queues_refuse_plain_http():
    stack = new_stack()
    build(stack)
    t = template(stack)
    policies = t.find_resources("AWS::SQS::QueuePolicy")
    denied = [
        s for p in policies.values() for s in p["Properties"]["PolicyDocument"]["Statement"] if s["Effect"] == "Deny"
    ]
    assert len(denied) == 2
    assert all(s["Condition"] == {"Bool": {"aws:SecureTransport": "false"}} for s in denied)


# Requirement: The alarm is opt in


def test_no_alarm_unless_requested():
    stack = new_stack()
    build(stack, consumer("a"), consumer("b", event_types=("x",)))
    template(stack).resource_count_is("AWS::CloudWatch::Alarm", 0)


def test_one_alarm_per_dead_letter_queue_when_requested():
    stack = new_stack()
    build(stack, consumer("a"), consumer("b", event_types=("x",)), dead_letter_alarm=DeadLetterAlarmSpec())
    t = template(stack)
    alarms = t.find_resources("AWS::CloudWatch::Alarm")
    assert len(alarms) == 2
    dead_ids = set(without_redrive(t))
    for alarm in alarms.values():
        p = alarm["Properties"]
        assert p["MetricName"] == "ApproximateNumberOfMessagesVisible"
        assert p["Namespace"] == "AWS/SQS"
        assert p["Threshold"] == 1
        assert p["ComparisonOperator"] == "GreaterThanOrEqualToThreshold"
        assert p["TreatMissingData"] == "notBreaching"
        assert p["Dimensions"][0]["Value"]["Fn::GetAtt"][0] in dead_ids


def test_alarm_action_is_added_only_with_a_topic():
    stack = new_stack()
    topic = sns.Topic(stack, "Ops")
    build(stack, dead_letter_alarm=DeadLetterAlarmSpec(alarm_topic=topic, threshold=3, evaluation_periods=2))
    template(stack).has_resource_properties(
        "AWS::CloudWatch::Alarm",
        {"Threshold": 3, "EvaluationPeriods": 2, "AlarmActions": [{"Ref": Match.string_like_regexp("Ops")}]},
    )
    stack2 = new_stack()
    build(stack2, dead_letter_alarm=DeadLetterAlarmSpec())
    props = next(iter(template(stack2).find_resources("AWS::CloudWatch::Alarm").values()))["Properties"]
    assert "AlarmActions" not in props


@pytest.mark.parametrize("kwargs", [{"threshold": 0}, {"threshold": -1}, {"evaluation_periods": 0}])
def test_invalid_alarm_settings_raise(kwargs):
    with pytest.raises(ValueError):
        DeadLetterAlarmSpec(**kwargs)


# Requirement: Ids are stable

ADOPTER_IDS = ConsumerIds(
    queue="BillingQueue",
    dead_letter_queue="BillingDlq",
    subscription="BillingSubscription",
    queue_policy="BillingQueuePolicy",
    dead_letter_queue_policy="BillingDlqPolicy",
    event_source_mapping="BillingMapping",
    alarm="BillingDlqAlarm",
)


def test_the_synthesised_ids_equal_the_fixture_ids():
    stack = new_stack()
    fn = function(stack)
    build(
        stack,
        consumer(function=fn, ids=ADOPTER_IDS),
        topic_logical_id="OrdersTopic",
        dead_letter_alarm=DeadLetterAlarmSpec(),
    )
    t = template(stack)
    assert set(t.find_resources("AWS::SNS::Topic")) == {"OrdersTopic"}
    assert set(queues(t)) == {"BillingQueue", "BillingDlq"}
    assert set(t.find_resources("AWS::SNS::Subscription")) == {"BillingSubscription"}
    assert set(t.find_resources("AWS::SQS::QueuePolicy")) == {"BillingQueuePolicy", "BillingDlqPolicy"}
    assert set(t.find_resources("AWS::Lambda::EventSourceMapping")) == {"BillingMapping"}
    assert set(t.find_resources("AWS::CloudWatch::Alarm")) == {"BillingDlqAlarm"}


def test_explicit_physical_names_are_used():
    stack = new_stack()
    build(stack, consumer(queue_name="billing-q", dead_letter_queue_name="billing-dlq"))
    names = {q["Properties"]["QueueName"] for q in queues(template(stack)).values()}
    assert names == {"billing-q", "billing-dlq"}


def test_ids_do_not_depend_on_the_order_of_consumers():
    one, two = new_stack(), new_stack()
    a, b = consumer("a"), consumer("b", event_types=("x",))
    build(one, a, b)
    build(two, b, a)
    assert set(template(one).to_json()["Resources"]) == set(template(two).to_json()["Resources"])


# Event source mapping, grants and the anti patterns


def function_actions(t: Template) -> set[str]:
    out: set[str] = set()
    for policy in t.find_resources("AWS::IAM::Policy").values():
        for st in policy["Properties"]["PolicyDocument"]["Statement"]:
            out.update(st["Action"] if isinstance(st["Action"], list) else [st["Action"]])
    return out


def test_the_event_source_mapping_carries_the_explicit_batch_size():
    stack = new_stack()
    build(stack, consumer(function=function(stack), batch_size=7))
    t = template(stack)
    t.has_resource_properties("AWS::Lambda::EventSourceMapping", {"BatchSize": 7})
    t.resource_count_is("AWS::Lambda::EventSourceMapping", 1)


def test_mapping_options_are_passed_through_and_off_by_default():
    stack = new_stack()
    build(stack, consumer(function=function(stack)))
    t = template(stack)
    props = next(iter(t.find_resources("AWS::Lambda::EventSourceMapping").values()))["Properties"]
    assert "FunctionResponseTypes" not in props and "ScalingConfig" not in props
    stack2 = new_stack()
    build(stack2, consumer(function=function(stack2), report_batch_item_failures=True, max_concurrency=5))
    template(stack2).has_resource_properties(
        "AWS::Lambda::EventSourceMapping",
        {"FunctionResponseTypes": ["ReportBatchItemFailures"], "ScalingConfig": {"MaximumConcurrency": 5}},
    )


def test_the_function_receives_the_three_sqs_actions_and_nothing_else():
    stack = new_stack()
    build(stack, consumer(function=function(stack)))
    assert function_actions(template(stack)) == {
        "sqs:ReceiveMessage",
        "sqs:DeleteMessage",
        "sqs:GetQueueAttributes",
    }


def test_the_function_grant_is_on_the_consumer_queue_only_not_on_the_dead_letter_queue():
    stack = new_stack()
    build(stack, consumer(function=function(stack)))
    t = template(stack)
    main_id = next(iter(with_redrive(t)))
    (policy,) = t.find_resources("AWS::IAM::Policy").values()
    (statement,) = policy["Properties"]["PolicyDocument"]["Statement"]
    assert statement["Resource"] == {"Fn::GetAtt": [main_id, "Arn"]}


def test_nothing_grants_publish_to_the_topic():
    stack = new_stack()
    build(stack, consumer(function=function(stack)))
    t = template(stack)
    statements = [
        s for p in t.find_resources("AWS::SNS::TopicPolicy").values() for s in p["Properties"]["PolicyDocument"]["Statement"]
    ]
    assert statements and all(s["Effect"] == "Deny" for s in statements)
    assert not any(a.startswith("sns:") for a in function_actions(t))


def test_the_queue_policy_lets_only_this_topic_send():
    stack = new_stack()
    build(stack)
    t = template(stack)
    topic_id = next(iter(t.find_resources("AWS::SNS::Topic")))
    allows = [
        s
        for p in t.find_resources("AWS::SQS::QueuePolicy").values()
        for s in p["Properties"]["PolicyDocument"]["Statement"]
        if s["Effect"] == "Allow"
    ]
    assert len(allows) == 1
    assert allows[0]["Action"] == "sqs:SendMessage"
    assert allows[0]["Principal"] == {"Service": "sns.amazonaws.com"}
    assert allows[0]["Condition"] == {"ArnEquals": {"aws:SourceArn": {"Ref": topic_id}}}


def test_visibility_timeout_must_cover_the_function_timeout():
    stack = new_stack()
    with pytest.raises(ValueError, match="visibility_timeout"):
        build(stack, consumer(visibility_timeout=Duration.seconds(30), function=function(stack, timeout=60)))


def test_connect_wires_a_function_created_later_and_only_once():
    stack = new_stack()
    events = build(stack)
    fn = function(stack)
    events.connect("billing", fn)
    template(stack).resource_count_is("AWS::Lambda::EventSourceMapping", 1)
    with pytest.raises(ValueError, match="already"):
        events.connect("billing", function(stack, "Other"))
    with pytest.raises(ValueError, match="unknown"):
        events.connect("nope", fn)


def test_a_consumer_cannot_be_wired_to_publish_to_its_own_topic_by_the_package():
    stack = new_stack()
    events = build(stack, consumer(function=function(stack)))
    assert not hasattr(events, "grant_publish")
    assert all(not a.startswith("sns:") for a in function_actions(template(stack)))


def test_the_whole_stack_declares_no_export():
    stack = new_stack()
    build(stack, consumer(function=function(stack)), dead_letter_alarm=DeadLetterAlarmSpec())
    assert "Outputs" not in template(stack).to_json()


# Least privilege on the key policy: SNS may use the key only for the queue it delivers to


def test_the_key_policy_lets_sns_use_the_key_only_for_this_account_and_two_actions():
    stack = new_stack()
    key = kms.Key(stack, "Key")
    build(stack, consumer("billing", encryption_key=key), consumer("shipping", event_types=("s",), encryption_key=key))
    (key_resource,) = template(stack).find_resources("AWS::KMS::Key").values()
    sns_statements = [
        s for s in key_resource["Properties"]["KeyPolicy"]["Statement"] if s["Principal"] == {"Service": "sns.amazonaws.com"}
    ]
    assert sns_statements  # identical statements of two consumers collapse into one
    for statement in sns_statements:
        assert set(statement["Action"]) == {"kms:Decrypt", "kms:GenerateDataKey"}
        assert statement["Condition"] == {"StringEquals": {"aws:SourceAccount": {"Ref": "AWS::AccountId"}}}


def test_no_sns_statement_is_added_to_a_key_policy_when_the_default_encryption_is_used():
    stack = new_stack()
    build(stack)
    template(stack).resource_count_is("AWS::KMS::Key", 0)


# The fixture of an adopter: the whole template is pinned, so a change is a deliberate decision


def test_the_adopter_fixture_template_is_pinned():
    from tests.helpers import assert_matches_snapshot

    stack = new_stack()
    key = kms.Key(stack, "Key")
    ops = sns.Topic(stack, "Ops")
    fn = function(stack)
    build(
        stack,
        consumer(function=fn, ids=ADOPTER_IDS, encryption_key=key),
        consumer("shipping", event_types=("order.shipped",), max_receive_count=3, batch_size=1),
        topic_logical_id="OrdersTopic",
        dead_letter_alarm=DeadLetterAlarmSpec(alarm_topic=ops),
    )
    assert_matches_snapshot(template(stack).to_json()["Resources"], "domain_events")
