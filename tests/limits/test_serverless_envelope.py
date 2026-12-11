"""Requirements: cost lines follow the mechanism, the binding limit is named, 80 percent warns, above a limit refuses."""
import pytest

from cdk_auto_platform.models.limits.serverless_envelope import evaluate_envelope
from cdk_auto_platform.models.limits.serverless_limits import (
    ServerlessAssumptions,
    constant,
    identity_cost_per_month,
    request_cost_per_million,
)
from cdk_auto_platform.models.limits.serverless_workload import (
    AuthorizerProfile,
    FixedMonthlyLine,
    FunctionProfile,
    Mechanism,
    RaisedLimit,
)
from tests.limits.envelope_fixtures import workload, with_authorizer


def figure(envelope, key):
    return next(f for f in envelope.figures if f.key == key)


def line(envelope, name):
    return next((c for c in envelope.cost_lines if c.name == name), None)


# Task 1.2: the figures of 02-nonfunctional.md, pinned
def test_the_reference_profile_binds_on_concurrency_near_4700_requests_per_second():
    e = evaluate_envelope(workload())
    assert e.binding.key == "lambda_concurrency"
    assert round(figure(e, "lambda_concurrency").declared) == 170
    assert figure(e, "lambda_concurrency").limit == 800
    assert 4_690 < e.binding_requests_per_second < 4_720
    assert e.binding_users == pytest.approx(1_000_000 * 800 / 170, rel=1e-9)


def test_the_reference_profile_costs_9_73_usd_per_million_on_the_request_path():
    e = evaluate_envelope(workload())
    assert round(e.request_path_per_million, 2) == 9.73
    assert round(line(e, "command_function").usd_per_month / 100, 2) == 5.20  # per million, at 100 million requests
    assert round(e.request_path_per_million * 100) == 973
    # the default profile (512 MB) would give 5.98: using it for this workload understates the bill by 38 percent
    assert round(request_cost_per_million(ServerlessAssumptions()), 2) == 5.98


def test_the_reference_profile_binds_on_concurrency_before_burst_and_stays_inside_every_limit():
    e = evaluate_envelope(workload())
    assert not e.over and not e.warnings
    assert figure(e, "lambda_concurrency").percent > figure(e, "api_gateway_burst").percent > figure(e, "api_gateway_rate").percent


# Scenario: Custom authorizer
def test_a_custom_authorizer_prints_no_cognito_line_and_the_authorizer_line():
    e = evaluate_envelope(workload(users=1_000_000))
    assert line(e, "cognito_identity") is None
    assert line(e, "authorizer_function") is not None


# Scenario: Cognito Essentials
def test_cognito_essentials_identity_equals_the_recorded_constants():
    e = evaluate_envelope(workload(mechanism=Mechanism.COGNITO_ESSENTIALS))
    assert line(e, "cognito_identity").usd_per_month == identity_cost_per_month(ServerlessAssumptions())
    assert round(line(e, "cognito_identity").usd_per_month) == 14_850
    assert (1_000_000 - constant("cognito_essentials_free_mau").value) * constant("cognito_essentials_price_per_mau").value == 14_850


def test_cognito_plus_has_no_free_allowance():
    e = evaluate_envelope(workload(mechanism=Mechanism.COGNITO_PLUS))
    assert round(line(e, "cognito_identity").usd_per_month) == 20_000


def test_a_cognito_workload_without_an_authorizer_prints_no_authorizer_line():
    e = evaluate_envelope(workload(mechanism=Mechanism.COGNITO_ESSENTIALS, authorizer=None))
    assert line(e, "authorizer_function") is None
    assert round(e.request_path_per_million, 2) == round(3.50 + 5.2 + 0.75, 2)


def test_a_cognito_workload_that_declares_an_authorizer_pays_for_it():
    e = evaluate_envelope(workload(mechanism=Mechanism.COGNITO_ESSENTIALS))
    assert line(e, "authorizer_function") is not None


def test_usage_plans_add_the_key_limits_and_no_cost_line():
    plain = evaluate_envelope(workload(mechanism=Mechanism.CUSTOM_AUTHORIZER))
    metered = evaluate_envelope(workload(mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN, api_keys=500, usage_plans=3, plans_per_key=2))
    assert {f.key for f in metered.figures} - {f.key for f in plain.figures} == {"api_keys", "usage_plans", "plans_per_key"}
    assert [c.name for c in metered.cost_lines] == [c.name for c in plain.cost_lines]


def test_key_limits_are_checked_only_when_the_workload_declares_them():
    keys = {f.key for f in evaluate_envelope(workload()).figures}
    assert keys.isdisjoint({"api_keys", "usage_plans", "plans_per_key", "dynamodb_hot_partition_writes"})


def test_a_key_count_without_the_usage_plan_mechanism_is_refused():
    with pytest.raises(ValueError, match="api_keys"):
        evaluate_envelope(workload(api_keys=500))


# Requirement: fixed monthly lines are the product's
# Scenario: A declared line
def test_a_declared_fixed_line_enters_the_total_with_its_name():
    base = evaluate_envelope(workload())
    e = evaluate_envelope(workload(fixed_monthly_lines=(FixedMonthlyLine("streams", 37),)))
    assert line(e, "streams").usd_per_month == 37
    assert e.monthly_total == pytest.approx(base.monthly_total + 37)


def test_the_total_is_the_sum_of_every_line():
    e = evaluate_envelope(workload(mechanism=Mechanism.COGNITO_ESSENTIALS, fixed_monthly_lines=(FixedMonthlyLine("a", 1.5), FixedMonthlyLine("b", 2))))
    assert e.monthly_total == pytest.approx(sum(c.usd_per_month for c in e.cost_lines))
    assert {"a", "b", "cognito_identity", "api_gateway"} <= {c.name for c in e.cost_lines}


def test_a_fixed_line_may_not_reuse_a_computed_line_name():
    with pytest.raises(ValueError, match="command_function"):
        evaluate_envelope(workload(fixed_monthly_lines=(FixedMonthlyLine("command_function", 1),)))


# Requirement: the binding limit is named
def test_every_applicable_limit_has_value_limit_percent_and_verdict():
    e = evaluate_envelope(workload())
    assert {f.key for f in e.figures} == {"api_gateway_rate", "api_gateway_burst", "lambda_concurrency", "integration_timeout"}
    for f in e.figures:
        assert f.declared > 0 and f.limit > 0 and f.verdict in ("ok", "warn", "over")
        assert f.percent == pytest.approx(100 * f.declared / f.limit)
        assert f.unit


def test_the_binding_limit_is_the_highest_percentage():
    e = evaluate_envelope(workload(peak_requests_per_second=1_000, burst_requests_per_second=4_500, concurrency_budget=None))
    assert e.binding.key == "api_gateway_burst"
    assert e.binding.percent == max(f.percent for f in e.figures)


def test_a_tie_goes_to_the_first_limit_in_the_table():
    # burst: 2,500 of 5,000; concurrency: 2,500 per second times 200 ms is 500 of 1,000. Both are 50 percent.
    e = evaluate_envelope(workload(peak_requests_per_second=2_500, burst_requests_per_second=2_500, concurrency_budget=None, command=FunctionProfile(180, 128)))
    assert figure(e, "api_gateway_burst").percent == figure(e, "lambda_concurrency").percent == 50
    assert e.binding.key == "api_gateway_burst"


def test_a_profile_limit_binds_without_implying_a_number_of_users():
    slow = FunctionProfile(duration_ms=29_000, memory_mb=128)
    e = evaluate_envelope(workload(command=slow, concurrency_budget=None, raised_limits=(RaisedLimit("lambda_concurrency", 100_000, "approved"),)))
    assert figure(e, "integration_timeout").percent == pytest.approx(100)
    assert e.binding.key == "integration_timeout"
    assert e.binding_users is None and e.binding_requests_per_second is None


# Scenario: Authorizer cached
def test_a_cached_authorizer_counts_only_the_declared_share_of_misses():
    cached = evaluate_envelope(workload(authorizer=with_authorizer(cache_ttl_seconds=300, cache_miss_share=0.1)))
    assert figure(cached, "lambda_concurrency").declared == pytest.approx(1_000 * (0.150 + 0.020 * 0.1))
    assert "10%" in cached.concurrency_note and "cache" in cached.concurrency_note


def test_without_a_cache_the_concurrency_counts_the_authorizer_on_every_request():
    e = evaluate_envelope(workload())
    assert figure(e, "lambda_concurrency").declared == pytest.approx(170)
    assert "every request" in e.concurrency_note


def test_a_cached_authorizer_is_billed_only_for_its_misses():
    full = evaluate_envelope(workload())
    cached = evaluate_envelope(workload(authorizer=with_authorizer(cache_ttl_seconds=300, cache_miss_share=0.1)))
    assert line(cached, "authorizer_function").usd_per_month == pytest.approx(line(full, "authorizer_function").usd_per_month * 0.1)


def test_a_cache_ttl_above_the_maximum_is_over_the_limit():
    e = evaluate_envelope(workload(authorizer=with_authorizer(cache_ttl_seconds=3_601, cache_miss_share=0.1)))
    f = figure(e, "authorizer_cache_ttl")
    assert (f.declared, f.limit, f.verdict) == (3_601, 3_600, "over")


def test_a_cache_ttl_of_zero_has_no_cache_limit_figure():
    assert "authorizer_cache_ttl" not in {f.key for f in evaluate_envelope(workload()).figures}


def test_the_hottest_key_is_checked_against_one_partition():
    e = evaluate_envelope(workload(hottest_key_writes_per_second=900))
    f = figure(e, "dynamodb_hot_partition_writes")
    assert (f.declared, f.limit, f.verdict) == (900, 1_000, "warn")


# Requirement: eighty percent warns
# Scenario: At the threshold
def test_eighty_percent_warns_and_names_the_limit():
    e = evaluate_envelope(workload(peak_requests_per_second=4_000, burst_requests_per_second=4_000, concurrency_budget=None, command=FunctionProfile(10, 128), authorizer=with_authorizer(duration_ms=1)))
    f = figure(e, "api_gateway_burst")
    assert (f.declared, f.limit, f.percent, f.verdict) == (4_000, 5_000, 80.0, "warn")
    assert [w.key for w in e.warnings] == ["api_gateway_burst"]
    assert not e.over


def test_just_under_eighty_percent_is_ok():
    e = evaluate_envelope(workload(peak_requests_per_second=3_999, burst_requests_per_second=3_999, concurrency_budget=None, command=FunctionProfile(10, 128), authorizer=with_authorizer(duration_ms=1)))
    assert figure(e, "api_gateway_burst").verdict == "ok" and not e.warnings


def test_exactly_one_hundred_percent_warns_and_does_not_refuse():
    e = evaluate_envelope(workload(peak_requests_per_second=5_000, burst_requests_per_second=5_000, concurrency_budget=None, command=FunctionProfile(10, 128), authorizer=with_authorizer(duration_ms=1)))
    assert figure(e, "api_gateway_burst").verdict == "warn" and not e.over


def test_the_reference_profile_warns_on_concurrency_at_3765_requests_per_second():
    e = evaluate_envelope(workload(peak_requests_per_second=3_765, burst_requests_per_second=3_765))
    assert figure(e, "lambda_concurrency").verdict == "warn"
    assert figure(e, "api_gateway_burst").verdict == "ok"
    e = evaluate_envelope(workload(peak_requests_per_second=3_764, burst_requests_per_second=3_764))
    assert figure(e, "lambda_concurrency").verdict == "ok"


# Requirement: above a limit the synth refuses (evaluation side)
# Scenario: Over the key limit
def test_above_a_limit_the_verdict_is_over_and_names_the_limit():
    e = evaluate_envelope(workload(mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN, api_keys=10_001))
    assert [f.key for f in e.over] == ["api_keys"]
    assert (e.over[0].declared, e.over[0].limit) == (10_001, 10_000)


# Scenario: Raised with a reason
def test_a_raised_limit_replaces_the_recorded_value_and_keeps_the_reason():
    e = evaluate_envelope(
        workload(peak_requests_per_second=5_000, burst_requests_per_second=5_000, concurrency_budget=None, raised_limits=(RaisedLimit("lambda_concurrency", 3_000, "quota case 123 approved"),))
    )
    f = figure(e, "lambda_concurrency")
    assert f.limit == 3_000 and f.raised_reason == "quota case 123 approved"
    assert f.declared == pytest.approx(850) and f.verdict == "ok"
    assert not e.over


def test_a_raised_limit_still_refuses_above_the_raised_value():
    e = evaluate_envelope(workload(peak_requests_per_second=20_000, burst_requests_per_second=20_000, concurrency_budget=None, raised_limits=(RaisedLimit("lambda_concurrency", 3_000, "approved"),)))
    assert "lambda_concurrency" in [f.key for f in e.over] and figure(e, "lambda_concurrency").limit == 3_000


def test_raising_one_limit_does_not_silence_another():
    e = evaluate_envelope(
        workload(
            mechanism=Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN,
            api_keys=10_001,
            raised_limits=(RaisedLimit("lambda_concurrency", 3_000, "approved"),),
        )
    )
    assert [f.key for f in e.over] == ["api_keys"]


def test_a_concurrency_budget_above_the_account_limit_is_refused():
    with pytest.raises(ValueError, match="concurrency_budget"):
        evaluate_envelope(workload(concurrency_budget=1_500))
    e = evaluate_envelope(workload(concurrency_budget=1_500, raised_limits=(RaisedLimit("lambda_concurrency", 3_000, "approved"),)))
    assert figure(e, "lambda_concurrency").limit == 1_500


def test_without_a_budget_the_account_limit_is_the_concurrency_limit():
    e = evaluate_envelope(workload(concurrency_budget=None))
    assert figure(e, "lambda_concurrency").limit == constant("lambda_concurrency_default").value


# Pure function of the declaration
def test_the_evaluation_is_deterministic():
    assert evaluate_envelope(workload()) == evaluate_envelope(workload())


def test_the_evaluation_rejects_something_that_is_not_a_workload():
    with pytest.raises(ValueError, match="ServerlessWorkload"):
        evaluate_envelope({"users": 1})


@pytest.mark.parametrize("field,bad", (("users", 0), ("peak_requests_per_second", -5), ("mechanism", "cognito")))
def test_a_declaration_changed_after_construction_is_validated_again(field, bad):
    w = workload()
    object.__setattr__(w, field, bad)
    with pytest.raises(ValueError, match=field):
        evaluate_envelope(w)


def test_a_nested_profile_changed_after_construction_is_validated_again():
    w = workload()
    object.__setattr__(w.command, "duration_ms", 0)
    with pytest.raises(ValueError, match="duration_ms"):
        evaluate_envelope(w)


def test_a_carried_constant_is_flagged_on_its_figure():
    e = evaluate_envelope(workload(hottest_key_writes_per_second=10))
    assert figure(e, "dynamodb_hot_partition_writes").carried is True
    assert figure(e, "api_gateway_burst").carried is False


# docs/serverless-limits.md: every figure cites a constant
def docs() -> str:
    from pathlib import Path

    return (Path(__file__).resolve().parents[2] / "docs" / "serverless-limits.md").read_text()


def test_the_docs_cite_the_constant_of_every_limit_and_its_unit():
    from cdk_auto_platform.models.limits.serverless_workload import ENVELOPE_LIMITS

    text = docs()
    for key, spec in ENVELOPE_LIMITS.items():
        row = next(r for r in text.splitlines() if r.startswith(f"| `{key}`"))
        assert spec.constant_name in row and spec.unit in row, key
        assert ("yes" if spec.adjustable else "no") in row.split("|")[-2], key


def test_the_docs_figures_match_the_evaluation_of_the_worked_workload():
    text = docs()
    e = evaluate_envelope(workload())
    for fragment in ("$5.20 per million", "$9.73 per million", "$973 per month", "170 of 800", "about 4,706 requests per second", "$5.98 per million", "38 percent"):
        assert fragment in text, fragment
    assert round(e.request_path_per_million, 2) == 9.73 and round(e.binding_requests_per_second) == 4_706


def test_the_docs_name_the_refresh_task_date_and_the_first_stale_warning():
    text = docs()
    assert "due 2027-05-25" in text and "2027-06-09" in text and "2027-06-08" in text


def test_the_library_code_names_no_product_and_declares_no_fixed_line():
    import re
    from pathlib import Path

    from cdk_auto_platform.models.limits import serverless_envelope, serverless_workload
    from cdk_auto_platform.packages.serverless_limits import envelope_report

    for module in (serverless_workload, serverless_envelope, envelope_report):
        source = Path(module.__file__).read_text().lower()
        assert not re.search(r"\b(kinesis|config|iden-q|iden_q|xtellaris|cloudwatch|secrets manager)\b", source), module.__name__
