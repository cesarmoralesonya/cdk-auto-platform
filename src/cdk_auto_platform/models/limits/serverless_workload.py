"""The declared workload of a serverless stack and the limits it is checked against.

Nothing here has a default that counts: users, rates and profiles are declared by the owner of the stack, and fixed
monthly lines belong to the product, never to the library. The figures are assumptions until someone measures them.
"""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Tuple, Union

from cdk_auto_platform.models.limits.serverless_limits import HOURS_PER_MONTH, constant

Number = Union[int, float]

SECONDS_PER_MONTH = HOURS_PER_MONTH * 3600

# Names of the lines the evaluation computes: a fixed line may not reuse one, or the total would be ambiguous.
COMPUTED_LINE_NAMES = ("api_gateway", "command_function", "authorizer_function", "dynamodb", "cognito_identity")


def _missing(field: str) -> ValueError:
    return ValueError(f"{field} is required: declare it, the library has no default for it")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _number(field: str, value: Any) -> Number:
    """A finite number above zero."""
    if value is None:
        raise _missing(field)
    if not _is_number(value) or value <= 0:
        raise ValueError(f"{field} must be a number greater than zero, got {value!r}")
    return value


def _count(field: str, value: Any) -> int:
    """A whole number above zero."""
    if value is None:
        raise _missing(field)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field} must be a whole number greater than zero, got {value!r}")
    return value


@dataclass(frozen=True)
class LimitSpec:
    """One limit of the envelope: its constant, the unit the declared value is in and whether the source lets it be raised."""

    key: str
    label: str
    constant_name: str
    unit: str
    adjustable: bool
    scales_with_load: bool


def _spec(key: str, label: str, constant_name: str, unit: str, adjustable: bool, scales_with_load: bool) -> Tuple[str, LimitSpec]:
    return key, LimitSpec(key, label, constant_name, unit, adjustable, scales_with_load)


# Order is the tie break of the binding limit. `adjustable` is true only where the source of the constant says so.
ENVELOPE_LIMITS: Dict[str, LimitSpec] = dict(
    (
        _spec("api_gateway_rate", "API Gateway steady rate", "apigw_rest_throttle_rate_default", "requests per second", True, True),
        _spec("api_gateway_burst", "API Gateway burst", "apigw_rest_throttle_burst_default", "requests per second", False, True),
        _spec("lambda_concurrency", "Lambda concurrency", "lambda_concurrency_default", "concurrent executions", True, True),
        _spec("integration_timeout", "API Gateway integration timeout", "apigw_integration_timeout_default", "milliseconds", True, False),
        _spec("api_keys", "API keys", "apigw_api_keys_per_region", "API keys", False, False),
        _spec("usage_plans", "usage plans", "apigw_usage_plans_per_region", "usage plans", False, False),
        _spec("plans_per_key", "usage plans per API key", "apigw_usage_plans_per_api_key", "usage plans", False, False),
        _spec("authorizer_cache_ttl", "authorizer cache TTL", "apigw_authorizer_cache_ttl_max", "seconds", False, False),
        _spec("dynamodb_hot_partition_writes", "DynamoDB hottest partition writes", "dynamodb_partition_write_units", "write units per second", False, True),
    )
)


class Mechanism(Enum):
    """How callers are identified. Cognito carries a per user price; a custom authorizer carries none of its own."""

    COGNITO_ESSENTIALS = "cognito-essentials"
    COGNITO_PLUS = "cognito-plus"
    CUSTOM_AUTHORIZER = "custom-authorizer"
    CUSTOM_AUTHORIZER_USAGE_PLAN = "custom-authorizer+usage-plan"

    @property
    def is_cognito(self) -> bool:
        return self in (Mechanism.COGNITO_ESSENTIALS, Mechanism.COGNITO_PLUS)

    @property
    def tier(self) -> Optional[str]:
        return {Mechanism.COGNITO_ESSENTIALS: "essentials", Mechanism.COGNITO_PLUS: "plus"}.get(self)

    @property
    def metered(self) -> bool:
        return self is Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN


@dataclass(frozen=True)
class FunctionProfile:
    """Duration and memory of the function every request is assumed to run."""

    duration_ms: Number
    memory_mb: Number

    def __post_init__(self) -> None:
        _number("duration_ms", self.duration_ms)
        _number("memory_mb", self.memory_mb)


@dataclass(frozen=True)
class AuthorizerProfile:
    """The request authorizer: its function, the cache TTL and, when there is a cache, the share of requests that still miss it."""

    duration_ms: Number
    memory_mb: Number
    cache_ttl_seconds: Number
    cache_miss_share: Optional[float] = None

    def __post_init__(self) -> None:
        _number("duration_ms", self.duration_ms)
        _number("memory_mb", self.memory_mb)
        if self.cache_ttl_seconds is None:
            raise _missing("cache_ttl_seconds")
        if not _is_number(self.cache_ttl_seconds) or self.cache_ttl_seconds < 0:
            raise ValueError(f"cache_ttl_seconds must be a number of zero or more, got {self.cache_ttl_seconds!r}")
        if self.cache_ttl_seconds == 0:
            if self.cache_miss_share is not None:
                raise ValueError("cache_miss_share must be left out when cache_ttl_seconds is 0: without a cache every request misses")
        else:
            if self.cache_miss_share is None:
                raise ValueError("cache_miss_share is required when cache_ttl_seconds is above 0: declare the share of requests that miss the cache")
            if not _is_number(self.cache_miss_share) or not 0 < self.cache_miss_share <= 1:
                raise ValueError(f"cache_miss_share must be above 0 and at most 1, got {self.cache_miss_share!r}")

    @property
    def miss_share(self) -> float:
        return 1.0 if self.cache_miss_share is None else float(self.cache_miss_share)


@dataclass(frozen=True)
class FixedMonthlyLine:
    """A monthly cost that does not follow requests. It is the product's: the library declares none."""

    name: str
    usd_per_month: Number

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("a fixed monthly line needs a name")
        if not _is_number(self.usd_per_month) or self.usd_per_month <= 0:
            raise ValueError(f"fixed monthly line {self.name!r} needs an amount above zero, got {self.usd_per_month!r}")
        if self.name in COMPUTED_LINE_NAMES:
            raise ValueError(f"fixed monthly line {self.name!r} reuses the name of a computed line: {list(COMPUTED_LINE_NAMES)}")


@dataclass(frozen=True)
class RaisedLimit:
    """A limit the owner has had raised: the limit, the new value and the reason. A blank reason is refused."""

    limit: str
    value: Number
    reason: str

    def __post_init__(self) -> None:
        spec = ENVELOPE_LIMITS.get(self.limit)
        if spec is None:
            raise ValueError(f"raised limit {self.limit!r} is not a known limit; known: {sorted(ENVELOPE_LIMITS)}")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError(f"raised limit {self.limit!r} needs a reason: say who raised it and where it is recorded")
        if not spec.adjustable:
            raise ValueError(f"raised limit {self.limit!r}: the source of the limit does not let it be raised, so a declaration cannot change it")
        recorded = constant(spec.constant_name).value
        if not _is_number(self.value) or self.value <= recorded:
            raise ValueError(f"raised limit {self.limit!r} must be above the recorded {recorded:,}, got {self.value!r}")


def _checked(field: str, value: Any, kind: type) -> Any:
    if value is None:
        raise _missing(field)
    if not isinstance(value, kind):
        raise ValueError(f"{field} must be a {kind.__name__}, got {type(value).__name__}")
    return value


def _tuple_of(field: str, value: Any, kind: type) -> Tuple[Any, ...]:
    if value is None:
        return ()
    if not isinstance(value, (tuple, list)):
        raise ValueError(f"{field} must be a tuple of {kind.__name__}")
    for item in value:
        _checked(field, item, kind)
    return tuple(value)


@dataclass(frozen=True)
class ServerlessWorkload:
    """What a serverless stack is declared to carry. Required fields have no default, and a missing one is refused by name.

    `authorizer` may be left out only for a Cognito mechanism, which has no Lambda authorizer unless one is declared.
    `concurrency_budget` is the share of the account concurrency the API path may use; left out, the account limit is.
    """

    users: int
    requests_per_user_per_month: int
    peak_requests_per_second: Number
    burst_requests_per_second: Number
    command: FunctionProfile
    authorizer: Optional[AuthorizerProfile]
    mechanism: Mechanism
    concurrency_budget: Optional[int] = None
    api_keys: Optional[int] = None
    usage_plans: Optional[int] = None
    plans_per_key: Optional[int] = None
    hottest_key_writes_per_second: Optional[Number] = None
    fixed_monthly_lines: Tuple[FixedMonthlyLine, ...] = ()
    raised_limits: Tuple[RaisedLimit, ...] = ()

    def __post_init__(self) -> None:
        # A frozen declaration can still be changed with object.__setattr__: every nested value is validated again.
        _count("users", self.users)
        _count("requests_per_user_per_month", self.requests_per_user_per_month)
        _number("peak_requests_per_second", self.peak_requests_per_second)
        _number("burst_requests_per_second", self.burst_requests_per_second)
        mechanism = _checked("mechanism", self.mechanism, Mechanism)
        command = _checked("command", self.command, FunctionProfile)
        object.__setattr__(self, "command", FunctionProfile(command.duration_ms, command.memory_mb))
        if self.authorizer is None:
            if not mechanism.is_cognito:
                raise ValueError("authorizer is required for a custom authorizer: declare its profile and cache TTL")
        else:
            a = _checked("authorizer", self.authorizer, AuthorizerProfile)
            object.__setattr__(self, "authorizer", AuthorizerProfile(a.duration_ms, a.memory_mb, a.cache_ttl_seconds, a.cache_miss_share))
        if self.burst_requests_per_second < self.peak_requests_per_second:
            raise ValueError(
                f"burst_requests_per_second ({self.burst_requests_per_second}) is below peak_requests_per_second "
                f"({self.peak_requests_per_second}): the burst contains the peak"
            )
        average = self.users * self.requests_per_user_per_month / SECONDS_PER_MONTH
        if self.peak_requests_per_second < average:
            raise ValueError(
                f"peak_requests_per_second ({self.peak_requests_per_second}) is below the average of {average:,.1f} per second "
                f"that users and requests_per_user_per_month imply: check the units, the peak is per second and the volume per month"
            )
        for field in ("concurrency_budget", "api_keys", "usage_plans", "plans_per_key"):
            if getattr(self, field) is not None:
                _count(field, getattr(self, field))
        if self.hottest_key_writes_per_second is not None:
            _number("hottest_key_writes_per_second", self.hottest_key_writes_per_second)
        for field in ("api_keys", "usage_plans", "plans_per_key"):
            if getattr(self, field) is not None and not mechanism.metered:
                raise ValueError(f"{field} applies only to the {Mechanism.CUSTOM_AUTHORIZER_USAGE_PLAN.value} mechanism, got {mechanism.value}")
        lines = tuple(FixedMonthlyLine(l.name, l.usd_per_month) for l in _tuple_of("fixed_monthly_lines", self.fixed_monthly_lines, FixedMonthlyLine))
        names = [l.name for l in lines]
        for name in sorted(set(n for n in names if names.count(n) > 1)):
            raise ValueError(f"fixed monthly line {name!r} is declared twice")
        object.__setattr__(self, "fixed_monthly_lines", lines)
        raised = tuple(RaisedLimit(r.limit, r.value, r.reason) for r in _tuple_of("raised_limits", self.raised_limits, RaisedLimit))
        keys = [r.limit for r in raised]
        for key in sorted(set(k for k in keys if keys.count(k) > 1)):
            raise ValueError(f"limit {key!r} is raised twice: declare one value and one reason")
        object.__setattr__(self, "raised_limits", raised)

    @property
    def requests_per_month(self) -> int:
        return self.users * self.requests_per_user_per_month

    def raised(self, key: str) -> Optional[RaisedLimit]:
        return next((r for r in self.raised_limits if r.limit == key), None)
