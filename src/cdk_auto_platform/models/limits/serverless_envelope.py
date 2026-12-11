"""The envelope of a declared workload: per limit the declared value, the limit, the percentage used and a verdict, the
binding limit and the users it implies, and the cost lines by mechanism. A pure function: no network, no account, no clock.
"""

from dataclasses import dataclass, replace
from typing import Optional, Tuple

from cdk_auto_platform.models.limits.serverless_limits import (
    ServerlessAssumptions,
    constant,
    function_cost_per_million,
    identity_cost_per_month,
)
from cdk_auto_platform.models.limits.serverless_workload import ENVELOPE_LIMITS, ServerlessWorkload

WARN_AT_PERCENT = 80
OK, WARN, OVER = "ok", "warn", "over"


@dataclass(frozen=True)
class LimitFigure:
    key: str
    label: str
    declared: float
    limit: float
    unit: str
    percent: float
    verdict: str
    scales_with_load: bool
    carried: bool
    raised_to: Optional[float] = None
    raised_reason: Optional[str] = None


@dataclass(frozen=True)
class CostLine:
    name: str
    usd_per_month: float


@dataclass(frozen=True)
class Envelope:
    workload: ServerlessWorkload
    figures: Tuple[LimitFigure, ...]
    cost_lines: Tuple[CostLine, ...]
    request_path_per_million: float
    monthly_total: float
    binding: LimitFigure
    binding_requests_per_second: Optional[float]
    binding_users: Optional[float]
    concurrency_note: str

    @property
    def warnings(self) -> Tuple[LimitFigure, ...]:
        return tuple(f for f in self.figures if f.verdict == WARN)

    @property
    def over(self) -> Tuple[LimitFigure, ...]:
        return tuple(f for f in self.figures if f.verdict == OVER)


def _verdict(declared: float, limit: float) -> str:
    if declared > limit:
        return OVER
    return WARN if declared * 100 >= limit * WARN_AT_PERCENT else OK


def _concurrency(w: ServerlessWorkload) -> Tuple[float, str]:
    command_ms = w.command.duration_ms
    if w.authorizer is None:
        return w.peak_requests_per_second * command_ms / 1000, "Concurrency counts the command function only: no Lambda authorizer is declared."
    a = w.authorizer
    declared = w.peak_requests_per_second * (command_ms + a.duration_ms * a.miss_share) / 1000
    if a.cache_ttl_seconds == 0:
        return declared, "Concurrency counts the command function and the authorizer on every request: the authorizer cache TTL is 0."
    share = f"{a.miss_share * 100:g}%"
    return declared, (
        f"Concurrency counts the command function and the authorizer on {share} of requests only: "
        f"the authorizer cache TTL is {a.cache_ttl_seconds:g} s and {share} is the declared share of cache misses."
    )


def _concurrency_limit(w: ServerlessWorkload) -> float:
    account = w.raised("lambda_concurrency")
    account_limit = account.value if account else constant("lambda_concurrency_default").value
    if w.concurrency_budget is None:
        return account_limit
    if w.concurrency_budget > account_limit:
        raise ValueError(
            f"concurrency_budget ({w.concurrency_budget:,}) is above the account concurrency limit ({account_limit:,}): "
            f"lower the budget, or declare the raised account limit in raised_limits with its reason"
        )
    return w.concurrency_budget


def _figure(w: ServerlessWorkload, key: str, declared: float, limit: Optional[float] = None) -> LimitFigure:
    spec = ENVELOPE_LIMITS[key]
    raised = w.raised(key)
    if limit is None:
        limit = raised.value if raised else constant(spec.constant_name).value
    return LimitFigure(
        key=key,
        label=spec.label,
        declared=declared,
        limit=limit,
        unit=spec.unit,
        percent=100 * declared / limit,
        verdict=_verdict(declared, limit),
        scales_with_load=spec.scales_with_load,
        carried=not constant(spec.constant_name).verified,
        raised_to=raised.value if raised else None,
        raised_reason=raised.reason if raised else None,
    )


def _figures(w: ServerlessWorkload, concurrency: float) -> Tuple[LimitFigure, ...]:
    figures = [
        _figure(w, "api_gateway_rate", w.peak_requests_per_second),
        _figure(w, "api_gateway_burst", w.burst_requests_per_second),
        _figure(w, "lambda_concurrency", concurrency, _concurrency_limit(w)),
        _figure(w, "integration_timeout", w.command.duration_ms),
    ]
    for key in ("api_keys", "usage_plans", "plans_per_key"):
        if getattr(w, key) is not None:
            figures.append(_figure(w, key, getattr(w, key)))
    if w.authorizer is not None and w.authorizer.cache_ttl_seconds > 0:
        figures.append(_figure(w, "authorizer_cache_ttl", w.authorizer.cache_ttl_seconds))
    if w.hottest_key_writes_per_second is not None:
        figures.append(_figure(w, "dynamodb_hot_partition_writes", w.hottest_key_writes_per_second))
    return tuple(figures)


def _cost_lines(w: ServerlessWorkload) -> Tuple[Tuple[CostLine, ...], float]:
    per_million = [("api_gateway", constant("apigw_rest_price_per_million_requests").value)]
    per_million.append(("command_function", function_cost_per_million(w.command.duration_ms, w.command.memory_mb)))
    if w.authorizer is not None:
        a = w.authorizer
        per_million.append(("authorizer_function", function_cost_per_million(a.duration_ms, a.memory_mb) * a.miss_share))
    per_million.append(("dynamodb", constant("dynamodb_on_demand_price_per_million_reads").value + constant("dynamodb_on_demand_price_per_million_writes").value))
    millions = w.requests_per_month / 1_000_000
    lines = [CostLine(name, value * millions) for name, value in per_million]
    if w.mechanism.is_cognito:
        lines.append(CostLine("cognito_identity", identity_cost_per_month(ServerlessAssumptions(monthly_active_users=w.users, identity_tier=w.mechanism.tier))))
    lines.extend(CostLine(f.name, float(f.usd_per_month)) for f in w.fixed_monthly_lines)
    return tuple(lines), sum(value for _, value in per_million)


def evaluate_envelope(workload: ServerlessWorkload) -> Envelope:
    """Evaluate a declared workload against the recorded limits. It raises only for a declaration that contradicts itself."""
    if not isinstance(workload, ServerlessWorkload):
        raise ValueError(f"evaluate_envelope needs a ServerlessWorkload, got {type(workload).__name__}")
    # A frozen declaration can still be changed with object.__setattr__: validate it again and evaluate the normalised copy.
    workload = replace(workload)
    concurrency, note = _concurrency(workload)
    figures = _figures(workload, concurrency)
    binding = figures[0]
    for figure in figures[1:]:
        if figure.percent > binding.percent:
            binding = figure
    scales = binding.scales_with_load
    factor = binding.limit / binding.declared
    lines, per_million = _cost_lines(workload)
    return Envelope(
        workload=workload,
        figures=figures,
        cost_lines=lines,
        request_path_per_million=per_million,
        monthly_total=sum(c.usd_per_month for c in lines),
        binding=binding,
        binding_requests_per_second=workload.peak_requests_per_second * factor if scales else None,
        binding_users=workload.users * factor if scales else None,
        concurrency_note=note,
    )
