"""Requirement: Messaging follows the style."""
import pytest
from aws_cdk.assertions import Template

from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from tests.composition.support import add_consumer, build_cell

QUEUE = "AWS::SQS::Queue"
TOPIC = "AWS::SNS::Topic"


# Scenario: Synchronous
@pytest.mark.parametrize("auth", ["cognito", "custom-authorizer", "custom-authorizer+usage-plan-authorizer"])
def test_a_synchronous_platform_has_no_messaging_stack_and_no_queue(auth):
    cell = build_cell("synchronous", auth)
    assert ServerlessConcern.MESSAGING not in cell.platform.stacks
    for stack in cell.platform.stacks.values():
        template = Template.from_stack(stack)
        assert template.find_resources(QUEUE) == {} and template.find_resources(TOPIC) == {}
    assert [s.node.id for s in cell.app.node.children if "messaging" in s.node.id] == []


# Scenario: Event driven
@pytest.mark.parametrize("auth", ["cognito", "custom-authorizer", "custom-authorizer+usage-plan-authorizer"])
def test_an_event_driven_platform_has_the_messaging_stack(auth):
    cell = build_cell("event_driven", auth)
    assert ServerlessConcern.MESSAGING in cell.platform.stacks
    assert cell.platform.stacks[ServerlessConcern.MESSAGING].node.id == "acme-shop-dev-messaging"


def test_the_event_driven_messaging_stack_takes_the_events_and_is_deployed_before_compute():
    cell = build_cell("event_driven", "cognito")
    events = add_consumer(cell.platform)
    messaging, compute = (cell.platform.stacks[c] for c in (ServerlessConcern.MESSAGING, ServerlessConcern.COMPUTE))
    assert events.queues["billing"] is not None
    assert Template.from_stack(messaging).find_resources(QUEUE)
    assert messaging in compute.dependencies


def test_the_api_stack_is_deployed_after_compute_in_both_styles():
    for style in ("synchronous", "event_driven"):
        platform = build_cell(style, "cognito").platform
        assert platform.stacks[ServerlessConcern.COMPUTE] in platform.stacks[ServerlessConcern.API].dependencies
