"""Requirement: The limits are reported."""
import pytest
from aws_cdk.assertions import Annotations, Match

from cdk_auto_platform.models.limits.serverless_limits import ServerlessAssumptions
from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from tests.composition.support import build_cell

REPORT = Match.string_like_regexp("^Serverless limits,")


# Scenario: Report
@pytest.mark.parametrize("style", ["synchronous", "event_driven"])
def test_a_fixture_synthesised_through_the_builder_carries_the_information_annotation(style):
    cell = build_cell(style, "cognito")
    assert Annotations.from_stack(cell.platform.stacks[ServerlessConcern.API]).find_info("*", REPORT)


def test_the_report_is_written_once_per_platform_and_not_per_stack():
    cell = build_cell("event_driven", "cognito")
    found = [c for c, s in cell.platform.stacks.items() if Annotations.from_stack(s).find_info("*", REPORT)]
    assert found == [ServerlessConcern.API]


def test_assumptions_are_a_parameter_of_the_report():
    from aws_cdk import App

    from tests.composition.support import build, enrol_orders, spec_for

    platform = build(App(), "synchronous", spec_for("cognito"), limits_assumptions=ServerlessAssumptions(requests_per_user_per_month=1234))
    enrol_orders(platform)
    messages = Annotations.from_stack(platform.stacks[ServerlessConcern.API]).find_info("*", REPORT)
    assert "1234 requests per user per month" in messages[0].entry.data


def test_the_report_does_not_change_the_template():
    first = build_cell("synchronous", "cognito")
    assert "Serverless limits" not in str(first.template(ServerlessConcern.API).to_json())
