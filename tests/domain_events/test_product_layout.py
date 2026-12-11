"""The measured product layout (change add-domain-events-construct-path, tasks 1.2 and 1.3).

The reference is a stack written the way the first adopter writes it: ``sns.Topic``, ``sqs.Queue``, the CDK
``SqsSubscription`` and ``SqsEventSource`` helpers. The library, given the construct ids a adopter states, must report
the same paths and render the same resources.
"""

import re

import pytest
from aws_cdk import Duration, Stack
from aws_cdk import aws_lambda_event_sources as sources
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as subs
from aws_cdk import aws_sqs as sqs
from aws_cdk.assertions import Template

from cdk_auto_platform.models.events.consumer_spec import ConsumerConstructIds, ConsumerIds
from cdk_auto_platform.packages.domain_events import DomainEvents
from tests.domain_events.path_fixtures import PATH_KEY, path_stack
from tests.domain_events.test_domain_events import ATTRIBUTE, consumer, function

PRODUCERS = ("estate", "iam", "billing", "search")
CONSUMERS = (("communications", "auth"), ("reporting", "sync"), ("audit", "trail"), ("notifier", "mail"))
EVENT_TYPES = ("thing.created", "thing.updated")


def names(producer: str) -> list:
    return [f"{c}-{f}-consumes-{producer}" for c, f in CONSUMERS]


def reference_stack() -> Stack:
    """16 consumers over four producers: 4 topics, 16 queues, 16 dead letter queues, 16 policies, 16 subscriptions, 16 mappings."""
    stack = path_stack("Messaging")
    for producer in PRODUCERS:
        topic = sns.Topic(stack, f"{producer}-topic", topic_name=f"{producer}-topic")
        for name in names(producer):
            dead = sqs.Queue(stack, f"{name}-dlq", queue_name=f"{name}-dlq", retention_period=Duration.days(14))
            queue = sqs.Queue(
                stack, f"{name}-queue", queue_name=f"{name}-queue", visibility_timeout=Duration.seconds(180),
                retention_period=Duration.days(4),
                dead_letter_queue=sqs.DeadLetterQueue(queue=dead, max_receive_count=5),
            )
            topic.add_subscription(
                subs.SqsSubscription(
                    queue,
                    raw_message_delivery=False,
                    filter_policy={ATTRIBUTE: sns.SubscriptionFilter.string_filter(allowlist=list(EVENT_TYPES))},
                )
            )
            fn = function(stack, f"{name}-handler")
            fn.add_event_source(sources.SqsEventSource(queue, batch_size=10))
    return stack


def reference_ids(stack: Stack) -> dict:
    """The construct ids and logical ids a real stack holds, read from its tree and template: what an adopter states."""
    template = Template.from_stack(stack).to_json()["Resources"]
    by_path = {r["Metadata"][PATH_KEY]: logical for logical, r in template.items()}
    out = {"topics": {p: by_path[f"Messaging/{p}-topic/Resource"] for p in PRODUCERS}}
    for producer in PRODUCERS:
        for name in names(producer):
            queue_node = stack.node.find_child(f"{name}-queue")
            subscription_id = next(c.node.id for c in queue_node.node.children if c.node.id not in ("Resource", "Policy"))
            mapping_id = next(
                c.node.id for c in stack.node.find_child(f"{name}-handler").node.children if c.node.id.startswith("SqsEventSource:")
            )
            p = f"Messaging/{name}"
            out[name] = dict(
                subscription=subscription_id, mapping=mapping_id,
                ids=ConsumerIds(
                    queue=by_path[f"{p}-queue/Resource"], dead_letter_queue=by_path[f"{p}-dlq/Resource"],
                    queue_policy=by_path[f"{p}-queue/Policy/Resource"],
                    subscription=by_path[f"Messaging/{name}-queue/{subscription_id}/Resource"],
                    event_source_mapping=by_path[f"Messaging/{name}-handler/{mapping_id}/Resource"],
                ),
            )
    return out


def library_stack(stated: dict, **kwargs) -> Stack:
    stack = path_stack("Messaging")
    for producer in PRODUCERS:
        specs = [
            consumer(
                name, event_types=EVENT_TYPES, retention=Duration.days(4), dead_letter_retention=Duration.days(14),
                queue_name=f"{name}-queue", dead_letter_queue_name=f"{name}-dlq",
                ids=stated[name]["ids"],
                construct_ids=ConsumerConstructIds(
                    queue=f"{name}-queue", dead_letter_queue=f"{name}-dlq", subscription=stated[name]["subscription"],
                    event_source_mapping=stated[name]["mapping"],
                ),
                function=function(stack, f"{name}-handler"),
            )
            for name in names(producer)
        ]
        DomainEvents(
            stack, f"{producer}-events", topic_name=f"{producer}-topic", event_type_attribute=ATTRIBUTE, consumers=specs,
            topic_construct_id=f"{producer}-topic", topic_logical_id=stated["topics"][producer],
            tls_only_policies=False, sqs_managed_encryption=False, construct_path="hand_built", **kwargs,
        )
    return stack


@pytest.fixture(scope="module")
def reference():
    stack = reference_stack()
    return stack, reference_ids(stack)


def typed_paths(stack: Stack) -> list:
    return sorted((r["Type"], r["Metadata"][PATH_KEY]) for r in Template.from_stack(stack).to_json()["Resources"].values()
                  if r["Type"] in {"AWS::SNS::Topic", "AWS::SQS::Queue", "AWS::SQS::QueuePolicy", "AWS::SNS::Subscription",
                                   "AWS::Lambda::EventSourceMapping"})


def test_the_reference_has_the_measured_counts(reference):
    kinds = [kind for kind, _ in typed_paths(reference[0])]
    assert {k: kinds.count(k) for k in set(kinds)} == {
        "AWS::SNS::Topic": 4, "AWS::SQS::Queue": 32, "AWS::SQS::QueuePolicy": 16, "AWS::SNS::Subscription": 16,
        "AWS::Lambda::EventSourceMapping": 16,
    }


def test_the_product_pairs_of_the_measurement_have_this_shape(reference):
    _, stated = reference
    name = "communications-auth-consumes-iam"
    assert re.fullmatch(r"Messagingiamtopic[0-9A-F]{8}", stated[name]["subscription"])
    assert re.fullmatch(r"SqsEventSource:.+", stated[name]["mapping"])
    paths = [p for _, p in typed_paths(reference[0])]
    assert "Messaging/estate-topic/Resource" in paths
    assert f"Messaging/{name}-queue/Resource" in paths
    assert f"Messaging/{name}-dlq/Resource" in paths
    assert f"Messaging/{name}-queue/Policy/Resource" in paths


def test_the_library_paths_equal_the_product_paths_row_by_row(reference):
    ref_stack, stated = reference
    assert typed_paths(library_stack(stated)) == typed_paths(ref_stack)


def test_the_84_differences_of_2_5_0_are_the_ones_the_options_remove(reference):
    """Without the options the same 84 paths differ: 4 topics + 32 queues + 16 policies + 16 subscriptions + 16 mappings."""
    ref_stack, stated = reference
    plain = path_stack("Messaging")
    for producer in PRODUCERS:
        DomainEvents(
            plain, f"{producer}-events", topic_name=f"{producer}-topic", event_type_attribute=ATTRIBUTE,
            consumers=[
                consumer(name, event_types=EVENT_TYPES, ids=stated[name]["ids"], function=function(plain, f"{name}-handler"))
                for name in names(producer)
            ],
            topic_logical_id=stated["topics"][producer], tls_only_policies=False,
        )
    before = {p for _, p in typed_paths(plain)}
    after = {p for _, p in typed_paths(ref_stack)}
    assert len(after - before) == 84 and len(before - after) == 84


def test_the_resources_are_equal_with_the_option_and_the_cdk_grant(reference):
    """Task 1.3: the reference and the library render the same resources, ``Metadata`` included, once ids are pinned."""
    ref_stack, stated = reference
    ref = Template.from_stack(ref_stack).to_json()["Resources"]
    lib = Template.from_stack(library_stack(stated, poller_grant="cdk_consume_messages")).to_json()["Resources"]
    skipped = ("AWS::IAM::Role", "AWS::IAM::Policy", "AWS::Lambda::Function")  # the function and its role are the caller's
    left = {r["Metadata"][PATH_KEY]: r for r in lib.values() if r["Type"] not in skipped}
    right = {r["Metadata"][PATH_KEY]: r for r in ref.values() if r["Type"] not in skipped}
    assert left.keys() == right.keys()
    assert len(left) == 4 + 32 + 16 + 16 + 16
    for path in sorted(left):
        assert left[path] == right[path], path
