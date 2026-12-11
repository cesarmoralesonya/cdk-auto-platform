"""Requirements: the builder accepts a workload, a refusal leaves the app as it was, the template is unchanged."""
import pytest
from aws_cdk import App
from aws_cdk.assertions import Annotations, Match

from cdk_auto_platform.models.limits.serverless_limits import ServerlessAssumptions
from cdk_auto_platform.models.limits.serverless_workload import Mechanism
from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from tests.composition.support import build, build_cell, enrol_orders, spec_for
from tests.limits.envelope_fixtures import workload

ENVELOPE = Match.string_like_regexp("^Serverless envelope,")
LIMITS = Match.string_like_regexp("^Serverless limits,")


def api_stack(platform):
    return platform.stacks[ServerlessConcern.API]


@pytest.mark.parametrize("style", ["synchronous", "event_driven"])
def test_a_workload_adds_the_envelope_annotation_to_the_api_stack_once(style):
    app = App()
    platform = build(app, style, spec_for("custom-authorizer"), workload=workload())
    enrol_orders(platform)
    found = [c for c, s in platform.stacks.items() if Annotations.from_stack(s).find_info("*", ENVELOPE)]
    assert found == [ServerlessConcern.API]


def test_a_workload_replaces_the_reference_report_so_the_wrong_cognito_line_is_not_printed():
    platform = build(App(), "synchronous", spec_for("custom-authorizer"), workload=workload())
    enrol_orders(platform)
    assert Annotations.from_stack(api_stack(platform)).find_info("*", LIMITS) == []


def test_without_a_workload_the_reference_report_is_still_printed():
    platform = build(App(), "synchronous", spec_for("cognito"))
    enrol_orders(platform)
    assert Annotations.from_stack(api_stack(platform)).find_info("*", LIMITS)
    assert Annotations.from_stack(api_stack(platform)).find_info("*", ENVELOPE) == []


# Scenario: Builder refusal
def test_a_workload_over_a_limit_raises_and_leaves_no_stack_in_the_app():
    app = App()
    with pytest.raises(ValueError, match="API keys"):
        build(app, "synchronous", spec_for("custom-authorizer"), workload=workload(mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN, api_keys=10_001))
    assert list(app.node.children) == []


def test_a_refusal_leaves_the_children_a_caller_added_before_untouched():
    app = App()
    from aws_cdk import Stack

    Stack(app, "Existing")
    with pytest.raises(ValueError):
        build(app, "synchronous", spec_for("custom-authorizer"), workload=workload(mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN, api_keys=10_001))
    assert [c.node.id for c in app.node.children] == ["Existing"]


def test_a_workload_and_assumptions_together_are_refused_and_leave_the_app_untouched():
    app = App()
    with pytest.raises(ValueError, match="workload"):
        build(app, "synchronous", spec_for("cognito"), workload=workload(), limits_assumptions=ServerlessAssumptions())
    assert list(app.node.children) == []


def test_a_workload_must_be_a_workload_and_leaves_the_app_untouched():
    app = App()
    with pytest.raises(ValueError, match="ServerlessWorkload"):
        build(app, "synchronous", spec_for("cognito"), workload={"users": 1})
    assert list(app.node.children) == []


# Scenario: Template equality
@pytest.mark.parametrize("style", ["synchronous", "event_driven"])
def test_the_templates_are_equal_with_and_without_the_envelope(style):
    without = build_cell(style, "custom-authorizer")
    app = App()
    platform = build(app, style, spec_for("custom-authorizer"), workload=workload())
    enrol_orders(platform)
    for concern, stack in without.platform.stacks.items():
        from aws_cdk.assertions import Template

        assert Template.from_stack(stack).to_json() == Template.from_stack(platform.stacks[concern]).to_json(), concern
