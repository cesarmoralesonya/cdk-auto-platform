"""Requirements: the annotation, the refusal, the fixed lines in the report, the template and the stale message."""
from datetime import timedelta

import pytest
from aws_cdk import App, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk.assertions import Annotations, Match, Template

from cdk_auto_platform.models.limits.serverless_limits import STALE_AFTER_DAYS, SERVERLESS_LIMIT_CONSTANTS, READ_ON
from cdk_auto_platform.models.limits.serverless_workload import (
    ENVELOPE_LIMITS,
    FixedMonthlyLine,
    FunctionProfile,
    Mechanism,
    RaisedLimit,
)
from cdk_auto_platform.packages.serverless_limits.envelope_report import (
    REFRESH_DUE,
    REFRESH_TASK,
    report_serverless_envelope,
)
from tests.limits.envelope_fixtures import TODAY, workload, with_authorizer

ENVELOPE = Match.string_like_regexp("^Serverless envelope,")


def make_stack() -> Stack:
    stack = Stack(App(), "EnvelopeStack")
    dynamodb.Table(stack, "T", partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING))
    return stack


def infos(stack):
    return Annotations.from_stack(stack).find_info("*", Match.any_value())


def warnings(stack):
    return Annotations.from_stack(stack).find_warning("*", Match.any_value())


def info_text(stack) -> str:
    found = Annotations.from_stack(stack).find_info("*", ENVELOPE)
    assert len(found) == 1
    return found[0].entry.data


def label(key: str) -> str:
    return ENVELOPE_LIMITS[key].label


# Requirement: the report prints one information annotation
def test_one_information_annotation_carries_the_envelope():
    stack = make_stack()
    report_serverless_envelope(stack, workload(), TODAY)
    assert len(infos(stack)) == 1
    text = info_text(stack)
    assert "Assumptions are not measurements" in text
    assert "1,000,000 users" in text and "100 requests per user per month" in text
    assert "150 ms at 2048 MB" in text and "20 ms at 256 MB" in text
    assert "$9.73 per million requests" in text
    assert "Binding limit: " + label("lambda_concurrency") in text
    assert "about 4,706 requests per second" in text
    assert "no cache" in text.lower() or "every request" in text
    assert "docs/serverless-limits.md" in text


def test_the_annotation_prints_every_limit_with_value_limit_percent_and_verdict():
    stack = make_stack()
    report_serverless_envelope(stack, workload(), TODAY)
    text = info_text(stack)
    for key in ("api_gateway_rate", "api_gateway_burst", "lambda_concurrency", "integration_timeout"):
        assert label(key) in text
    assert "170 of 800" in text and "21.2%" in text


def test_the_annotation_says_the_scaling_assumes_the_same_profile_and_heavy_endpoints_are_a_second_workload():
    stack = make_stack()
    report_serverless_envelope(stack, workload(), TODAY)
    text = info_text(stack)
    assert "same profile" in text
    assert "heavy endpoint" in text


def test_the_identity_line_follows_the_mechanism_in_the_annotation():
    custom, cognito = make_stack(), make_stack()
    report_serverless_envelope(custom, workload(), TODAY)
    report_serverless_envelope(cognito, workload(mechanism=Mechanism.COGNITO_ESSENTIALS), TODAY)
    assert "Cognito" not in info_text(custom)
    assert "authorizer" in info_text(custom).lower()
    assert "Cognito Essentials: $14,850 per month" in info_text(cognito)


# Scenario: A declared line
def test_a_fixed_line_is_named_in_the_annotation_and_added_to_the_total():
    stack = make_stack()
    w = workload(fixed_monthly_lines=(FixedMonthlyLine("streams", 37),))
    report_serverless_envelope(stack, w, TODAY)
    text = info_text(stack)
    assert "streams $37" in text
    assert "Fixed monthly lines: streams" in text
    assert "Total: $1,010 per month" in text  # 973.3 request path plus 37


def test_without_a_fixed_line_the_annotation_says_none_is_declared():
    stack = make_stack()
    report_serverless_envelope(stack, workload(), TODAY)
    assert "Fixed monthly lines: none declared" in info_text(stack)


def test_a_cached_authorizer_says_so_in_the_annotation():
    stack = make_stack()
    report_serverless_envelope(stack, workload(authorizer=with_authorizer(cache_ttl_seconds=300, cache_miss_share=0.1)), TODAY)
    text = info_text(stack)
    assert "10% of requests" in text and "cache" in text


def test_a_raised_limit_prints_its_reason():
    stack = make_stack()
    w = workload(concurrency_budget=None, raised_limits=(RaisedLimit("lambda_concurrency", 3_000, "quota case 123 approved"),))
    report_serverless_envelope(stack, w, TODAY)
    text = info_text(stack)
    assert "raised to 3,000" in text and "quota case 123 approved" in text


def test_a_carried_constant_is_flagged_in_the_annotation():
    stack = make_stack()
    report_serverless_envelope(stack, workload(hottest_key_writes_per_second=10), TODAY)
    text = info_text(stack)
    assert label("dynamodb_hot_partition_writes") + " 10 of 1,000 write units per second (1.0%, ok, carried over, not re-read)" in text
    assert label("api_gateway_burst") + " 1,000 of 5,000 requests per second (20.0%, ok)" in text


# Requirement: eighty percent warns
# Scenario: At the threshold
def test_a_limit_at_eighty_percent_adds_one_warning_naming_the_limit_the_value_and_the_limit():
    stack = make_stack()
    w = workload(peak_requests_per_second=4_000, burst_requests_per_second=4_000, concurrency_budget=None, command=FunctionProfile(10, 128), authorizer=with_authorizer(duration_ms=1))
    report_serverless_envelope(stack, w, TODAY)
    found = warnings(stack)
    assert len(found) == 1
    text = found[0].entry.data
    assert label("api_gateway_burst") in text and "4,000" in text and "5,000" in text and "80.0%" in text


def test_a_workload_under_eighty_percent_adds_no_warning():
    stack = make_stack()
    report_serverless_envelope(stack, workload(), TODAY)
    assert warnings(stack) == []


# Requirement: above a limit the synth refuses
# Scenario: Over the key limit
def test_above_a_limit_the_report_raises_naming_the_limit_the_value_and_the_way_out():
    stack = make_stack()
    with pytest.raises(ValueError) as error:
        report_serverless_envelope(stack, workload(mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN, api_keys=10_001), TODAY)
    message = str(error.value)
    assert label("api_keys") in message and "10,001" in message and "10,000" in message
    assert "raised_limits" in message


def test_a_refusal_leaves_no_annotation_on_the_scope():
    stack = make_stack()
    with pytest.raises(ValueError):
        report_serverless_envelope(stack, workload(mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN, api_keys=10_001), TODAY)
    assert infos(stack) == [] and warnings(stack) == []


def test_every_limit_over_is_named_in_one_refusal():
    stack = make_stack()
    with pytest.raises(ValueError) as error:
        report_serverless_envelope(
            stack,
            workload(mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN, api_keys=10_001, usage_plans=301),
            TODAY,
        )
    assert label("api_keys") in str(error.value) and label("usage_plans") in str(error.value)


# Scenario: Raised with a reason
def test_a_raised_limit_lets_the_report_pass_and_uses_the_raised_value():
    stack = make_stack()
    w = workload(peak_requests_per_second=5_000, burst_requests_per_second=5_000, concurrency_budget=None, raised_limits=(RaisedLimit("lambda_concurrency", 3_000, "approved"),))
    report_serverless_envelope(stack, w, TODAY)
    assert "850 of 3,000" in info_text(stack)


def test_raising_the_rate_does_not_raise_the_burst_and_the_burst_still_refuses():
    stack = make_stack()
    w = workload(peak_requests_per_second=14_000, burst_requests_per_second=14_000, concurrency_budget=None, raised_limits=(RaisedLimit("lambda_concurrency", 3_000, "approved"), RaisedLimit("api_gateway_rate", 20_000, "approved")))
    with pytest.raises(ValueError, match="burst"):
        report_serverless_envelope(stack, w, TODAY)


def test_the_report_rejects_something_that_is_not_a_workload():
    with pytest.raises(ValueError, match="ServerlessWorkload"):
        report_serverless_envelope(make_stack(), {"users": 1}, TODAY)


# Requirement: stale constants name the refresh
# Scenario: Stale
def test_a_constant_read_181_days_ago_warns_naming_the_constant_and_the_refresh_task():
    stack = make_stack()
    report_serverless_envelope(stack, workload(), READ_ON + timedelta(days=STALE_AFTER_DAYS + 1))
    stale = [w.entry.data for w in warnings(stack) if "Stale serverless constant" in w.entry.data]
    assert len(stale) == len(SERVERLESS_LIMIT_CONSTANTS)
    first = SERVERLESS_LIMIT_CONSTANTS[0]
    message = next(m for m in stale if first.name in m)
    assert first.read_on.isoformat() in message and first.source_url in message
    assert "docs/serverless-limits.md" in message and REFRESH_TASK in message and REFRESH_DUE.isoformat() in message


def test_a_constant_read_180_days_ago_does_not_warn():
    stack = make_stack()
    report_serverless_envelope(stack, workload(), READ_ON + timedelta(days=STALE_AFTER_DAYS))
    assert [w for w in warnings(stack) if "Stale" in w.entry.data] == []


def test_the_refresh_task_is_dated_2027_05_25_and_precedes_the_first_stale_warning():
    from datetime import date

    first_warning = READ_ON + timedelta(days=STALE_AFTER_DAYS + 1)
    assert REFRESH_DUE == date(2027, 5, 25)
    # The approved text says 2027-06-08, which is day 180 and does not warn (180 days is kept): the first warning is the 9th.
    assert first_warning == date(2027, 6, 9)
    assert REFRESH_DUE < first_warning
    stack = make_stack()
    report_serverless_envelope(stack, workload(), first_warning)
    assert any("first warning 2027-06-09" in w.entry.data for w in warnings(stack))


# Requirement: the template is unchanged
# Scenario: Template equality
def test_the_report_does_not_change_the_template():
    plain, reported = make_stack(), make_stack()
    report_serverless_envelope(reported, workload(fixed_monthly_lines=(FixedMonthlyLine("streams", 37),)), TODAY)
    assert Template.from_stack(plain).to_json() == Template.from_stack(reported).to_json()
    assert "Serverless envelope" not in str(Template.from_stack(reported).to_json())


def test_the_report_is_a_pure_function_of_its_arguments_and_the_day():
    one, two = make_stack(), make_stack()
    report_serverless_envelope(one, workload(), TODAY)
    report_serverless_envelope(two, workload(), TODAY)
    assert info_text(one) == info_text(two)
