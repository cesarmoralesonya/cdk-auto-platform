from datetime import date, timedelta
from pathlib import Path

import pytest
from aws_cdk import App, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk.assertions import Annotations, Match, Template

from cdk_auto_platform.models.limits.serverless_limits import (
    SERVERLESS_LIMIT_CONSTANTS,
    STALE_AFTER_DAYS,
    LimitConstant,
    ServerlessAssumptions,
    crossover_million_requests,
    identity_cost_per_month,
    request_cost_per_million,
)
from cdk_auto_platform.packages.serverless_limits.report import build_report, report_serverless_limits

READ_ON = max(c.read_on for c in SERVERLESS_LIMIT_CONSTANTS)


def make_stack() -> Stack:
    stack = Stack(App(), "LimitsStack")
    dynamodb.Table(
        stack,
        "T",
        partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
    )
    return stack


def infos(stack: Stack):
    return Annotations.from_stack(stack).find_info("*", Match.any_value())


def warnings(stack: Stack):
    return Annotations.from_stack(stack).find_warning("*", Match.any_value())


# Requirement: every constant carries its source and date


def test_every_constant_has_unit_https_source_and_date():
    assert SERVERLESS_LIMIT_CONSTANTS
    for c in SERVERLESS_LIMIT_CONSTANTS:
        assert c.unit.strip(), c.name
        assert c.source_url.startswith("https://"), c.name
        assert isinstance(c.read_on, date), c.name


def test_constant_names_are_unique():
    names = [c.name for c in SERVERLESS_LIMIT_CONSTANTS]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("field", ["unit", "source_url"])
def test_constant_without_source_or_unit_raises_and_names_it(field):
    kwargs = dict(name="orphan_price", value=1, unit="USD", source_url="https://example.com", read_on=date(2026, 12, 10))
    kwargs[field] = ""
    with pytest.raises(ValueError, match="orphan_price"):
        LimitConstant(**kwargs)


def test_non_https_source_raises():
    with pytest.raises(ValueError, match="orphan_price"):
        LimitConstant("orphan_price", 1, "USD", "http://example.com", date(2026, 12, 10))


# The figures of 02-nonfunctional.md


def test_defaults_reproduce_the_documented_figures():
    a = ServerlessAssumptions()
    assert round(request_cost_per_million(a), 2) == 5.98
    assert round(identity_cost_per_month(a), 2) == 14850.00
    assert round(crossover_million_requests(a)) == 12


def test_plus_tier_has_no_free_allowance():
    assert identity_cost_per_month(ServerlessAssumptions(identity_tier="plus")) == pytest.approx(20000.0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"monthly_active_users": 0},
        {"requests_per_user_per_month": -1},
        {"command_memory_mb": 0},
        {"identity_tier": "gold"},
    ],
)
def test_invalid_assumptions_raise(kwargs):
    with pytest.raises(ValueError):
        ServerlessAssumptions(**kwargs)


# Requirement: synth reports the serverless limits


def test_report_adds_one_information_annotation_with_the_figures():
    stack = make_stack()
    report_serverless_limits(stack, ServerlessAssumptions(), today=READ_ON)
    found = infos(stack)
    assert len(found) == 1
    text = found[0].entry.data
    assert "$5.98 per million requests" in text
    assert "$14,850 per month" in text
    assert "1,000,000 monthly active users" in text
    assert "about 12 million requests per month" in text
    assert "10,000 requests per second" in text
    assert "assumed" in text


def test_report_uses_the_given_assumptions():
    stack = make_stack()
    report_serverless_limits(stack, ServerlessAssumptions(monthly_active_users=110_000), today=READ_ON)
    assert "$1,500 per month" in infos(stack)[0].entry.data


def test_no_report_no_annotation():
    stack = make_stack()
    assert infos(stack) == []
    assert warnings(stack) == []


# Requirement: stale numbers warn


def test_fresh_constants_only_inform():
    stack = make_stack()
    report_serverless_limits(stack, today=READ_ON + timedelta(days=30))
    assert len(infos(stack)) == 1
    assert warnings(stack) == []


def test_exactly_the_budget_is_not_stale():
    stack = make_stack()
    report_serverless_limits(stack, today=READ_ON + timedelta(days=STALE_AFTER_DAYS))
    assert warnings(stack) == []


def test_stale_constant_warns_with_name_date_and_source():
    stack = make_stack()
    report_serverless_limits(stack, today=READ_ON + timedelta(days=STALE_AFTER_DAYS + 1))
    found = warnings(stack)
    assert found
    text = " ".join(w.entry.data for w in found)
    first = SERVERLESS_LIMIT_CONSTANTS[0]
    assert first.name in text
    assert first.read_on.isoformat() in text
    assert first.source_url in text
    assert len(infos(stack)) == 1


def test_stale_budget_is_180_days():
    assert STALE_AFTER_DAYS == 180


# Requirement: the template is unchanged


def test_template_is_equal_with_and_without_the_report():
    plain = Template.from_stack(make_stack()).to_json()
    stack = make_stack()
    report_serverless_limits(stack, today=READ_ON + timedelta(days=400))
    assert Template.from_stack(stack).to_json() == plain


def test_every_constant_is_named_in_the_doc():
    doc = (Path(__file__).parents[2] / "docs" / "serverless-limits.md").read_text()
    missing = [c.name for c in SERVERLESS_LIMIT_CONSTANTS if f"`{c.name}`" not in doc]
    assert missing == []


def test_carried_constants_are_unverified_and_named_in_the_report():
    carried = sorted(c.name for c in SERVERLESS_LIMIT_CONSTANTS if not c.verified)
    assert len(carried) == 6
    text = build_report(ServerlessAssumptions())
    assert all(name in text for name in carried)
    assert "authorizer cache at most 3,600 s (carried over, not re-read)" in text
    assert "(assumed: no load balancer, one task serves the load, to be measured) (carried over, not re-read)" in text


def test_the_read_label_is_the_oldest_verified_date_not_the_newest():
    from cdk_auto_platform.packages.serverless_limits import report as module

    assert f"re-read {min(c.read_on for c in SERVERLESS_LIMIT_CONSTANTS if c.verified).isoformat()}" in module._read_label()
