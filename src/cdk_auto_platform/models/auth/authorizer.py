from dataclasses import dataclass
from typing import Optional, Sequence, Union

from cdk_auto_platform.models.auth.mechanisms import MAX_AUTHORIZER_CACHE_TTL_SECONDS, FailMode


@dataclass(frozen=True)
class CustomAuthorizerSpec:
    """The decisions of a custom authorizer (A6). Nothing here has a usable default: each one is written by the consumer."""

    cache_ttl_seconds: Optional[int] = None
    fail_mode: Union[FailMode, str, None] = None
    identity_sources: Sequence[str] = ()
    open_reason: Optional[str] = None
    open_bound_seconds: Optional[int] = None

    def __post_init__(self):
        ttl = self.cache_ttl_seconds
        if isinstance(ttl, bool) or not isinstance(ttl, int) or ttl < 0:
            raise ValueError(f"A6: cache_ttl_seconds is required and must be an integer from 0 to {MAX_AUTHORIZER_CACHE_TTL_SECONDS}, got {ttl!r}")
        if ttl > MAX_AUTHORIZER_CACHE_TTL_SECONDS:
            raise ValueError(f"A6: cache_ttl_seconds {ttl} is above the maximum of {MAX_AUTHORIZER_CACHE_TTL_SECONDS} seconds, which cannot be raised")
        valid = [m.value for m in FailMode]
        try:
            mode = FailMode(self.fail_mode)
        except ValueError:
            raise ValueError(f"A6: fail_mode is required and must be one of {valid}, got {self.fail_mode!r}") from None
        object.__setattr__(self, "fail_mode", mode)
        if isinstance(self.identity_sources, (str, bytes)):
            raise ValueError("A6: identity_sources must be a sequence of strings, not a string")
        sources = tuple(self.identity_sources)
        if not all(isinstance(s, str) and s for s in sources):
            raise ValueError("A6: identity_sources must contain only non-empty strings")
        if ttl > 0 and not sources:
            raise ValueError("A6: identity_sources is required when cache_ttl_seconds is above 0, because the sources are the cache key")
        object.__setattr__(self, "identity_sources", sources)
        if mode is FailMode.OPEN:
            if not (isinstance(self.open_reason, str) and self.open_reason.strip()):
                raise ValueError("A6: fail_mode open requires open_reason, the written reason the authorizer may fail open")
            bound = self.open_bound_seconds
            if isinstance(bound, bool) or not isinstance(bound, int) or bound <= 0:
                raise ValueError("A6: fail_mode open requires open_bound_seconds, a positive bound on how long it may stay open")
        elif self.open_reason is not None or self.open_bound_seconds is not None:
            raise ValueError("A6: open_reason and open_bound_seconds apply only to fail_mode open; fail_mode closed takes neither")
