"""Serverless prices and account limits, each with its unit, source and the date it was read.

The values are recorded, never fetched: a network call at synth would make a build depend on a price API. A release
refreshes them, and `STALE_AFTER_DAYS` makes the report warn when nobody did.
"""

from dataclasses import dataclass
from datetime import date
from typing import Dict, Tuple, Union

STALE_AFTER_DAYS = 180
HOURS_PER_MONTH = 730
READ_ON = date(2026, 12, 10)

_APIGW_PRICING = "https://aws.amazon.com/api-gateway/pricing/"
_APIGW_QUOTAS = "https://docs.aws.amazon.com/general/latest/gr/apigateway.html"
_LAMBDA_PRICING = "https://aws.amazon.com/lambda/pricing/"
_LAMBDA_QUOTAS = "https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html"
_DYNAMODB_PRICING = "https://aws.amazon.com/dynamodb/pricing/"
_SQS_PRICING = "https://aws.amazon.com/sqs/pricing/"
_COGNITO_PRICING = "https://aws.amazon.com/cognito/pricing/"
_FARGATE_PRICING = "https://aws.amazon.com/ecs/pricing/"
_AUTHORIZER_DOC = (
    "https://docs.aws.amazon.com/apigateway/latest/developerguide/"
    "configure-api-gateway-lambda-authorization-with-console.html"
)
_DYNAMODB_THROTTLING_DOC = (
    "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottlingOnDemand.html"
)

_NOT_REREAD = "Not found in the page text on the re-read; value carried from 02-nonfunctional.md."


@dataclass(frozen=True)
class LimitConstant:
    """One price or limit. A constant without a unit or an https source is refused, and the error names it."""

    name: str
    value: Union[int, float]
    unit: str
    source_url: str
    read_on: date
    note: str = ""

    @property
    def verified(self) -> bool:
        """False when the value was carried over and not re-read on `read_on`; the note says why."""
        return not self.note

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("a limit constant needs a name")
        if not self.unit or not self.unit.strip():
            raise ValueError(f"limit constant {self.name!r} has no unit")
        if not isinstance(self.source_url, str) or not self.source_url.startswith("https://"):
            raise ValueError(f"limit constant {self.name!r} needs an https source_url, got {self.source_url!r}")
        if not isinstance(self.read_on, date):
            raise ValueError(f"limit constant {self.name!r} needs the date it was read")


def _c(name, value, unit, source, note="") -> LimitConstant:
    return LimitConstant(name, value, unit, source, READ_ON, note)


SERVERLESS_LIMIT_CONSTANTS: Tuple[LimitConstant, ...] = (
    # Prices
    _c("apigw_rest_price_per_million_requests", 3.50, "USD per million requests, first 333 million", _APIGW_PRICING),
    _c("lambda_price_per_million_requests", 0.20, "USD per million requests", _LAMBDA_PRICING),
    _c("lambda_price_per_gb_second_x86", 0.0000166667, "USD per GB second, x86", _LAMBDA_PRICING),
    _c("dynamodb_on_demand_price_per_million_reads", 0.125, "USD per million read request units", _DYNAMODB_PRICING),
    _c("dynamodb_on_demand_price_per_million_writes", 0.625, "USD per million write request units", _DYNAMODB_PRICING),
    _c("sqs_standard_price_per_million_requests", 0.40, "USD per million requests", _SQS_PRICING, _NOT_REREAD),
    _c("cognito_essentials_price_per_mau", 0.015, "USD per monthly active user above the free allowance", _COGNITO_PRICING),
    _c("cognito_plus_price_per_mau", 0.020, "USD per monthly active user", _COGNITO_PRICING),
    _c("cognito_essentials_free_mau", 10_000, "monthly active users, Lite and Essentials", _COGNITO_PRICING),
    _c(
        "fargate_price_per_vcpu_hour_x86",
        0.04048,
        "USD per vCPU hour, us-east-1 Linux x86",
        _FARGATE_PRICING,
        "Rate taken from AWS blogs, not found in the pricing page text.",
    ),
    _c(
        "fargate_price_per_gb_hour_x86",
        0.004445,
        "USD per GB hour, us-east-1 Linux x86",
        _FARGATE_PRICING,
        "Rate taken from AWS blogs, not found in the pricing page text.",
    ),
    # Account limits
    _c("apigw_rest_throttle_rate_default", 10_000, "requests per second steady per Region, adjustable", _APIGW_QUOTAS),
    _c(
        "apigw_rest_throttle_burst_default",
        5_000,
        "requests per second burst per Region, not adjustable",
        _APIGW_QUOTAS,
    ),
    _c("apigw_rest_throttle_rate_new_region", 2_500, "requests per second steady in some newer Regions", _APIGW_QUOTAS),
    _c("apigw_rest_throttle_burst_new_region", 1_250, "requests per second burst in some newer Regions", _APIGW_QUOTAS),
    _c("apigw_payload_max", 10, "megabytes, not adjustable", _APIGW_QUOTAS),
    _c(
        "apigw_integration_timeout_default",
        29_000,
        "milliseconds; the page lists it as adjustable for Regional and private APIs",
        _APIGW_QUOTAS,
    ),
    _c("apigw_usage_plans_per_region", 300, "usage plans per Region", _APIGW_QUOTAS),
    _c("apigw_usage_plans_per_api_key", 10, "usage plans per API key", _APIGW_QUOTAS),
    _c("apigw_api_keys_per_region", 10_000, "API keys per account per Region, not adjustable", _APIGW_QUOTAS),
    _c("apigw_authorizer_cache_ttl_max", 3_600, "seconds, cannot be increased", _AUTHORIZER_DOC, _NOT_REREAD),
    _c("lambda_concurrency_default", 1_000, "concurrent executions per Region, adjustable", _LAMBDA_QUOTAS),
    _c(
        "dynamodb_partition_read_units",
        3_000,
        "read units per second per partition",
        _DYNAMODB_THROTTLING_DOC,
        _NOT_REREAD,
    ),
    _c(
        "dynamodb_partition_write_units",
        1_000,
        "write units per second per partition",
        _DYNAMODB_THROTTLING_DOC,
        _NOT_REREAD,
    ),
)

_BY_NAME: Dict[str, LimitConstant] = {c.name: c for c in SERVERLESS_LIMIT_CONSTANTS}


def constant(name: str) -> LimitConstant:
    try:
        return _BY_NAME[name]
    except KeyError:
        raise ValueError(f"unknown limit constant {name!r}; known: {sorted(_BY_NAME)}") from None


def stale_constants(today: date, constants: Tuple[LimitConstant, ...] = SERVERLESS_LIMIT_CONSTANTS):
    """Constants read more than STALE_AFTER_DAYS before `today`."""
    return tuple(c for c in constants if (today - c.read_on).days > STALE_AFTER_DAYS)


_TIERS = ("essentials", "plus")


@dataclass(frozen=True)
class ServerlessAssumptions:
    """The reference workload. The defaults are the assumptions of 02-nonfunctional.md and are printed with every figure."""

    monthly_active_users: int = 1_000_000
    requests_per_user_per_month: int = 100
    command_ms: int = 150
    command_memory_mb: int = 512
    authorizer_ms: int = 20
    authorizer_memory_mb: int = 256
    identity_tier: str = "essentials"
    container_tasks: int = 2
    container_vcpu: float = 1.0
    container_memory_gb: float = 2.0

    def __post_init__(self) -> None:
        for field in (
            "monthly_active_users",
            "requests_per_user_per_month",
            "command_ms",
            "command_memory_mb",
            "authorizer_ms",
            "authorizer_memory_mb",
            "container_tasks",
            "container_vcpu",
            "container_memory_gb",
        ):
            if getattr(self, field) <= 0:
                raise ValueError(f"{field} must be greater than zero, got {getattr(self, field)!r}")
        if self.identity_tier not in _TIERS:
            raise ValueError(f"identity_tier must be one of {list(_TIERS)}, got {self.identity_tier!r}")

    @property
    def requests_per_month(self) -> int:
        return self.monthly_active_users * self.requests_per_user_per_month


def _function_cost_per_million(ms: float, memory_mb: float) -> float:
    gb_seconds = (ms / 1000) * (memory_mb / 1024) * 1_000_000
    return constant("lambda_price_per_million_requests").value + gb_seconds * constant("lambda_price_per_gb_second_x86").value


def request_cost_per_million(a: ServerlessAssumptions) -> float:
    """USD per million authenticated command requests: gateway, command function, authorizer, one read and one write."""
    return (
        constant("apigw_rest_price_per_million_requests").value
        + _function_cost_per_million(a.command_ms, a.command_memory_mb)
        + _function_cost_per_million(a.authorizer_ms, a.authorizer_memory_mb)
        + constant("dynamodb_on_demand_price_per_million_reads").value
        + constant("dynamodb_on_demand_price_per_million_writes").value
    )


def identity_cost_per_month(a: ServerlessAssumptions) -> float:
    """USD per month of the chosen Cognito tier at the assumed users. Plus has no free allowance."""
    if a.identity_tier == "plus":
        return a.monthly_active_users * constant("cognito_plus_price_per_mau").value
    billed = max(0, a.monthly_active_users - constant("cognito_essentials_free_mau").value)
    return billed * constant("cognito_essentials_price_per_mau").value


def container_cost_per_month(a: ServerlessAssumptions) -> float:
    """USD per month of the container alternative, compute only: no load balancer, whose price was not verified."""
    hourly = (
        a.container_vcpu * constant("fargate_price_per_vcpu_hour_x86").value
        + a.container_memory_gb * constant("fargate_price_per_gb_hour_x86").value
    )
    return a.container_tasks * hourly * HOURS_PER_MONTH


def crossover_million_requests(a: ServerlessAssumptions) -> float:
    """Millions of requests per month above which the container alternative is cheaper on compute alone."""
    return container_cost_per_month(a) / request_cost_per_million(a)


def function_cost_per_million(duration_ms: float, memory_mb: float) -> float:
    """USD per million invocations of one function: the request fee plus duration times memory times the GB second price."""
    return _function_cost_per_million(duration_ms, memory_mb)
