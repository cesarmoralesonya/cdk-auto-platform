import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Union

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


class QuotaPeriod(Enum):
    DAY = "DAY"
    WEEK = "WEEK"
    MONTH = "MONTH"


def _positive(value: Any, argument: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{argument} is required and must be a positive integer, got {value!r}; a usage plan has no default numbers")
    return value


@dataclass(frozen=True)
class PlanTier:
    """One usage plan: a rate and burst throttle and a quota with its period. Every number is written by the consumer.

    There is no field for a key: keys are data created at runtime and attached to a plan (A8).
    """

    name: Optional[str] = None
    rate_limit: Optional[int] = None
    burst_limit: Optional[int] = None
    quota_limit: Optional[int] = None
    quota_period: Union[QuotaPeriod, str, None] = None

    def __post_init__(self) -> None:
        if not (isinstance(self.name, str) and _NAME.match(self.name)):
            raise ValueError(f"name is required and must be 1 to 64 letters, digits, '-' or '_' starting with a letter or digit, got {self.name!r}")
        for argument in ("rate_limit", "burst_limit", "quota_limit"):
            _positive(getattr(self, argument), argument)
        try:
            period = QuotaPeriod(self.quota_period)
        except ValueError:
            raise ValueError(f"quota_period is required and must be one of {[p.value for p in QuotaPeriod]}, got {self.quota_period!r}") from None
        object.__setattr__(self, "quota_period", period)
