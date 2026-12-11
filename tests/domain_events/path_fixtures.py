"""Fixtures of change add-domain-events-construct-path: the default 2.5.0 layout and the measured product layout."""

from aws_cdk import App, Stack
from aws_cdk import aws_kms as kms
from aws_cdk import aws_sns as sns

from cdk_auto_platform.models.events.consumer_spec import DeadLetterAlarmSpec
from cdk_auto_platform.packages.domain_events import DomainEvents
from tests.domain_events.test_domain_events import ADOPTER_IDS, ATTRIBUTE, consumer, function

PATH_CONTEXT = {"aws:cdk:enable-path-metadata": True}
PATH_KEY = "aws:cdk:path"


def path_stack(name: str = "S", enabled: bool = True) -> Stack:
    return Stack(App(context=PATH_CONTEXT if enabled else {}), name)


def default_fixture(stack: Stack, **kwargs) -> DomainEvents:
    """Two consumers, one connected function, a key, an alarm and the TLS policies: every resource kind of the package."""
    key = kms.Key(stack, "Key")
    ops = sns.Topic(stack, "Ops")
    return DomainEvents(
        stack,
        "Events",
        topic_name="orders",
        event_type_attribute=ATTRIBUTE,
        consumers=[
            consumer(function=function(stack), ids=ADOPTER_IDS, encryption_key=key),
            consumer("shipping", event_types=("order.shipped",), max_receive_count=3, batch_size=1),
        ],
        topic_logical_id="OrdersTopic",
        dead_letter_alarm=DeadLetterAlarmSpec(alarm_topic=ops),
        **kwargs,
    )


def default_templates() -> dict:
    """The two shapes the 2.5.0 snapshot pins: pinned ids and fully derived ids, both with path metadata."""
    out = {}
    pinned = path_stack()
    default_fixture(pinned)
    out["pinned"] = App.of(pinned).synth().get_stack_by_name("S").template
    derived = path_stack()
    DomainEvents(
        derived,
        "Events",
        event_type_attribute=ATTRIBUTE,
        consumers=[consumer(function=function(derived)), consumer("shipping", event_types=("s",))],
        dead_letter_alarm=DeadLetterAlarmSpec(),
    )
    out["derived"] = App.of(derived).synth().get_stack_by_name("S").template
    return out
