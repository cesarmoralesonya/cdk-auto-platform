import re
from dataclasses import dataclass
from typing import Any, Optional, Sequence, Union

from cdk_auto_platform.models.auth.authorizer import CustomAuthorizerSpec
from cdk_auto_platform.models.auth.mechanisms import (
    AUTHENTICATORS_TEXT,
    PREFLIGHT_METHOD,
    AuthMechanism,
    KeySource,
)

_ROUTE = re.compile(r"^(ANY|GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) (/\S*)$")
AUTHENTICATORS = (AuthMechanism.COGNITO, AuthMechanism.CUSTOM_AUTHORIZER)


@dataclass(frozen=True)
class Throttle:
    rate_limit: int
    burst_limit: int

    def __post_init__(self):
        for name in ("rate_limit", "burst_limit"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer, got {value!r}")


@dataclass(frozen=True)
class RouteGroup:
    """A set of routes protected by one authenticator (A1) and, optionally, one meter (A4, A5).

    Routes are written "METHOD /path/{param}"; METHOD may be ANY and a trailing /* matches any suffix.
    There is no field for a key value (A8).
    """

    name: str
    routes: Sequence[str]
    mechanisms: Sequence[AuthMechanism] = ()
    public: bool = False
    key_source: Optional[KeySource] = None
    abuse_protection: bool = False
    user_pool: Any = None
    authorizer: Optional[CustomAuthorizerSpec] = None
    throttle: Optional[Throttle] = None

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("A1: a route group needs a non-empty name")
        name = self.name
        if isinstance(self.routes, (str, bytes)) or not self.routes:
            raise ValueError(f"A2: route group {name!r} needs a non-empty sequence of routes")
        routes = tuple(self.routes)
        bad = [r for r in routes if not (isinstance(r, str) and _ROUTE.match(r))]
        if bad:
            raise ValueError(f"A2: route group {name!r} has malformed routes {bad}; write them as 'METHOD /path'")
        object.__setattr__(self, "routes", routes)
        try:
            mechanisms = tuple(AuthMechanism(m) for m in self.mechanisms)
        except ValueError:
            raise ValueError(f"A1: route group {name!r} has an unknown mechanism; valid values are {[m.value for m in AuthMechanism]}") from None
        if len(set(mechanisms)) != len(mechanisms):
            raise ValueError(f"A1: route group {name!r} repeats a mechanism")
        object.__setattr__(self, "mechanisms", mechanisms)
        if self.key_source is not None:
            object.__setattr__(self, "key_source", KeySource(self.key_source))

        authenticators = [m for m in mechanisms if m in AUTHENTICATORS]
        count = len(authenticators) + (1 if self.public else 0)
        metered = AuthMechanism.USAGE_PLAN in mechanisms
        if count > 1:
            raise ValueError(
                f"A1: route group {name!r} has {count} authenticators; one authorizer per method is the rule. "
                f"Split the routes into separate groups (A7 allows different planes on different groups)"
            )
        if count == 0:
            if metered:
                raise ValueError(
                    f"A4: route group {name!r} has usage-plan and no authenticator; a key identifies and meters but does not authenticate. "
                    f"Add {AUTHENTICATORS_TEXT}"
                )
            raise ValueError(f"A1: route group {name!r} has no authenticator; choose exactly one of {AUTHENTICATORS_TEXT}")

        if self.public:
            if metered and not self.abuse_protection:
                raise ValueError(f"A4: public route group {name!r} may carry usage-plan only when declared as abuse protection (abuse_protection=True)")
        elif self.abuse_protection:
            raise ValueError(f"A4: abuse_protection applies only to a public group with usage-plan; route group {name!r} is not public")
        if self.public and self.abuse_protection and not metered:
            raise ValueError(f"A4: abuse_protection on route group {name!r} needs usage-plan; add it or drop abuse_protection")

        if AuthMechanism.COGNITO in mechanisms:
            pool = self.user_pool
            if pool is None or (isinstance(pool, str) and not pool.strip()):
                raise ValueError(f"A3: route group {name!r} uses cognito and needs a user pool reference (an id or a construct); it never skips itself")
        if AuthMechanism.CUSTOM_AUTHORIZER in mechanisms and not isinstance(self.authorizer, CustomAuthorizerSpec):
            raise ValueError(f"A6: route group {name!r} uses custom-authorizer and needs authorizer=CustomAuthorizerSpec(cache TTL, fail mode, identity sources)")

        if metered:
            if self.key_source is None:
                raise ValueError(f"A5: route group {name!r} has usage-plan and needs key_source, one of {[k.value for k in KeySource]}")
            if self.key_source is KeySource.AUTHORIZER and AuthMechanism.CUSTOM_AUTHORIZER not in mechanisms:
                raise ValueError(
                    f"A5: key source authorizer needs custom-authorizer on route group {name!r}; use key source header instead"
                )
        elif self.key_source is not None:
            raise ValueError(f"A5: route group {name!r} has a key_source and no usage-plan; add usage-plan or drop key_source")
        if self.throttle is not None and not isinstance(self.throttle, Throttle):
            raise ValueError(f"route group {name!r}: throttle must be a Throttle")

    @property
    def authenticator(self) -> str:
        if self.public:
            return "public"
        return next(m.value for m in self.mechanisms if m in AUTHENTICATORS)

    @property
    def is_metered(self) -> bool:
        return AuthMechanism.USAGE_PLAN in self.mechanisms

    def requires_key(self, method: str) -> bool:
        """A9: inside a metered group every method requires the key except the CORS preflight."""
        return self.is_metered and method.upper() != PREFLIGHT_METHOD

    def matches(self, method: str, path: str) -> bool:
        return any(_matches(r, method, path) for r in self.routes)


def _matches(route: str, method: str, path: str) -> bool:
    route_method, route_path = route.split(" ", 1)
    if route_method != "ANY" and route_method != method.upper():
        return False
    pattern = re.escape(route_path).replace(r"\{", "{").replace(r"\}", "}")
    pattern = re.sub(r"\{[^/{}]+\}", "[^/]+", pattern)
    if pattern.endswith(r"/\*"):
        pattern = pattern[: -len(r"/\*")] + r"(/.*)?"
    return re.fullmatch(pattern, path) is not None
