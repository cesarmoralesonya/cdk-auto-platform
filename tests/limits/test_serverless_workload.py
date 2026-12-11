"""Requirements: a workload is declared, never defaulted; raising a limit is a declaration with a reason."""
import math

import pytest

from cdk_auto_platform.models.limits.serverless_workload import (
    ENVELOPE_LIMITS,
    AuthorizerProfile,
    FixedMonthlyLine,
    FunctionProfile,
    Mechanism,
    RaisedLimit,
    ServerlessWorkload,
)
from cdk_auto_platform.models.limits.serverless_limits import constant
from tests.limits.envelope_fixtures import REFERENCE_PROFILE, workload

REQUIRED = (
    "users",
    "requests_per_user_per_month",
    "peak_requests_per_second",
    "burst_requests_per_second",
    "command",
    "authorizer",
    "mechanism",
)


# Scenario: Missing peak
@pytest.mark.parametrize("field", REQUIRED)
def test_a_missing_field_raises_and_names_it(field):
    arguments = {k: v for k, v in REFERENCE_PROFILE.items() if k != field}
    with pytest.raises(TypeError, match=field):
        ServerlessWorkload(**arguments)


@pytest.mark.parametrize("field", ("users", "requests_per_user_per_month", "peak_requests_per_second", "burst_requests_per_second", "command", "mechanism"))
def test_none_is_a_missing_value_and_names_the_field(field):
    with pytest.raises(ValueError, match=field):
        workload(**{field: None})


def test_the_authorizer_may_be_left_out_only_for_cognito():
    with pytest.raises(ValueError, match="authorizer"):
        workload(authorizer=None)
    assert workload(authorizer=None, mechanism=Mechanism.COGNITO_ESSENTIALS).authorizer is None


# Scenario: Non positive value
@pytest.mark.parametrize("field", ("users", "requests_per_user_per_month", "peak_requests_per_second", "burst_requests_per_second"))
@pytest.mark.parametrize("bad", (0, -1, -0.5))
def test_a_non_positive_value_raises_and_names_the_field(field, bad):
    with pytest.raises(ValueError, match=field):
        workload(**{field: bad})


@pytest.mark.parametrize("bad", (math.nan, math.inf, -math.inf, True, "1000"))
def test_a_value_that_is_not_a_finite_number_raises_and_names_the_field(bad):
    with pytest.raises(ValueError, match="peak_requests_per_second"):
        workload(peak_requests_per_second=bad)


@pytest.mark.parametrize("profile", (dict(duration_ms=0, memory_mb=2048), dict(duration_ms=150, memory_mb=0), dict(duration_ms=-1, memory_mb=1)))
def test_a_function_profile_refuses_non_positive_values(profile):
    with pytest.raises(ValueError, match="duration_ms|memory_mb"):
        FunctionProfile(**profile)


def test_the_profiles_must_be_profiles():
    with pytest.raises(ValueError, match="command"):
        workload(command="150 ms")
    with pytest.raises(ValueError, match="mechanism"):
        workload(mechanism="cognito")


def test_the_burst_may_not_be_below_the_peak():
    with pytest.raises(ValueError, match="burst_requests_per_second"):
        workload(peak_requests_per_second=2_000, burst_requests_per_second=1_000)


def test_the_peak_may_not_be_below_the_average_rate():
    # 100 million requests a month average 38 per second: a peak of 10 is a unit mix up, not a workload.
    with pytest.raises(ValueError, match="peak_requests_per_second"):
        workload(peak_requests_per_second=10, burst_requests_per_second=10)


# The authorizer cache is a declaration too
def test_a_cache_needs_the_declared_share_of_misses():
    with pytest.raises(ValueError, match="cache_miss_share"):
        AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=300)


@pytest.mark.parametrize("share", (0, -0.1, 1.5))
def test_the_share_of_misses_is_above_zero_and_at_most_one(share):
    with pytest.raises(ValueError, match="cache_miss_share"):
        AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=300, cache_miss_share=share)


def test_without_a_cache_every_request_misses_and_a_lower_share_is_refused():
    with pytest.raises(ValueError, match="cache_miss_share"):
        AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=0, cache_miss_share=0.5)
    assert AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=0).miss_share == 1.0


def test_a_negative_cache_ttl_is_refused_and_zero_is_allowed():
    with pytest.raises(ValueError, match="cache_ttl_seconds"):
        AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=-1)
    assert AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=0).cache_ttl_seconds == 0


# Optional declarations are never defaulted to a value that counts
def test_optional_declarations_default_to_not_declared():
    w = workload()
    assert (w.api_keys, w.usage_plans, w.plans_per_key, w.hottest_key_writes_per_second) == (None, None, None, None)
    assert w.fixed_monthly_lines == () and w.raised_limits == ()


def test_the_concurrency_budget_is_declared_or_the_account_limit_applies():
    assert workload(concurrency_budget=None).concurrency_budget is None
    with pytest.raises(ValueError, match="concurrency_budget"):
        workload(concurrency_budget=0)


@pytest.mark.parametrize("field", ("api_keys", "usage_plans", "plans_per_key", "hottest_key_writes_per_second"))
def test_an_optional_count_that_is_declared_must_be_positive(field):
    with pytest.raises(ValueError, match=field):
        workload(**{field: 0})


# Requirement: fixed monthly lines are the product's
def test_the_library_declares_no_fixed_line():
    assert workload().fixed_monthly_lines == ()


@pytest.mark.parametrize("name,usd", (("", 10), ("  ", 10), ("streams", 0), ("streams", -1), ("streams", math.nan), ("streams", True)))
def test_a_fixed_line_needs_a_name_and_a_positive_amount(name, usd):
    with pytest.raises(ValueError, match="fixed monthly line"):
        FixedMonthlyLine(name, usd)


def test_two_fixed_lines_may_not_share_a_name():
    with pytest.raises(ValueError, match="streams"):
        workload(fixed_monthly_lines=(FixedMonthlyLine("streams", 37), FixedMonthlyLine("streams", 5)))


# Scenario: Raised without a reason
@pytest.mark.parametrize("reason", ("", "   ", None))
def test_a_raised_limit_without_a_reason_raises(reason):
    with pytest.raises(ValueError, match="reason"):
        RaisedLimit("lambda_concurrency", 3_000, reason)


def test_a_raised_limit_must_name_a_known_limit():
    with pytest.raises(ValueError, match="no_such_limit"):
        RaisedLimit("no_such_limit", 3_000, "because")


def test_a_raised_value_must_be_above_the_recorded_limit():
    with pytest.raises(ValueError, match="lambda_concurrency"):
        RaisedLimit("lambda_concurrency", 1_000, "no change")
    with pytest.raises(ValueError, match="lambda_concurrency"):
        RaisedLimit("lambda_concurrency", 999, "lower")


@pytest.mark.parametrize("key", [k for k, spec in ENVELOPE_LIMITS.items() if not spec.adjustable])
def test_a_limit_the_source_does_not_let_you_raise_is_refused(key):
    with pytest.raises(ValueError, match=key):
        RaisedLimit(key, 10_000_000, "an increase was requested")


def test_the_same_limit_may_not_be_raised_twice():
    one = RaisedLimit("lambda_concurrency", 3_000, "first")
    two = RaisedLimit("lambda_concurrency", 4_000, "second")
    with pytest.raises(ValueError, match="lambda_concurrency"):
        workload(raised_limits=(one, two))


# Each constant carries its unit: the pairs are asserted, so a mix up of units fails here
EXPECTED_PAIRS = {
    "api_gateway_rate": ("apigw_rest_throttle_rate_default", "requests per second"),
    "api_gateway_burst": ("apigw_rest_throttle_burst_default", "requests per second"),
    "lambda_concurrency": ("lambda_concurrency_default", "concurrent executions"),
    "integration_timeout": ("apigw_integration_timeout_default", "milliseconds"),
    "api_keys": ("apigw_api_keys_per_region", "API keys"),
    "usage_plans": ("apigw_usage_plans_per_region", "usage plans"),
    "plans_per_key": ("apigw_usage_plans_per_api_key", "usage plans"),
    "authorizer_cache_ttl": ("apigw_authorizer_cache_ttl_max", "seconds"),
    "dynamodb_hot_partition_writes": ("dynamodb_partition_write_units", "write units per second"),
}


def test_every_limit_pairs_one_constant_with_one_unit():
    assert {k: (s.constant_name, s.unit) for k, s in ENVELOPE_LIMITS.items()} == EXPECTED_PAIRS


@pytest.mark.parametrize("key", sorted(EXPECTED_PAIRS))
def test_the_unit_of_a_limit_is_the_unit_of_its_constant(key):
    spec = ENVELOPE_LIMITS[key]
    recorded = constant(spec.constant_name).unit.lower()
    assert spec.unit.lower() in recorded, (key, recorded)


@pytest.mark.parametrize("key", [k for k, spec in ENVELOPE_LIMITS.items() if spec.adjustable])
def test_a_limit_marked_adjustable_is_adjustable_in_its_source(key):
    unit = constant(ENVELOPE_LIMITS[key].constant_name).unit.lower()
    assert "adjustable" in unit and "not adjustable" not in unit and "cannot" not in unit


@pytest.mark.parametrize("key", [k for k, spec in ENVELOPE_LIMITS.items() if not spec.adjustable])
def test_a_limit_not_marked_adjustable_is_not_claimed_adjustable_by_its_source(key):
    unit = constant(ENVELOPE_LIMITS[key].constant_name).unit.lower()
    assert "adjustable" not in unit or "not adjustable" in unit or "cannot" in unit
