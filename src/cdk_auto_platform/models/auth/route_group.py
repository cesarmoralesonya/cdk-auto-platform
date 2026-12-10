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
        self._normalise_routes()
        mechanisms = self._normalise_mechanisms()
        metered = AuthMechanism.USAGE_PLAN in mechanisms
        self._check_authenticators(mechanisms, metered)
        self._check_public_and_abuse(metered)
        self._check_cognito(mechanisms)
        self._check_custom_authorizer(mechanisms)
        self._check_metering(mechanisms, metered)
        if self.throttle is not None and not isinstance(self.throttle, Throttle):
            raise ValueError(f"route group {self.name!r}: throttle must be a Throttle")

    def _normalise_routes(self):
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

    def _normalise_mechanisms(self):
        name = self.name
        try:
            mechanisms = tuple(AuthMechanism(m) for m in self.mechanisms)
        except ValueError:
            raise ValueError(f"A1: route group {name!r} has an unknown mechanism; valid values are {[m.value for m in AuthMechanism]}") from None
        if len(set(mechanisms)) != len(mechanisms):
            raise ValueError(f"A1: route group {name!r} repeats a mechanism")
        object.__setattr__(self, "mechanisms", mechanisms)
        if self.key_source is not None:
            object.__setattr__(self, "key_source", KeySource(self.key_source))
        return mechanisms

    def _check_authenticators(self, mechanisms, metered):
        name = self.name
        count = len([m for m in mechanisms if m in AUTHENTICATORS]) + (1 if self.public else 0)
        if count > 1:
            raise ValueError(
                f"A1: route group {name!r} has {count} authenticators; one authorizer per method is the rule. "
                f"Split the routes into separate groups (A7 allows different planes on different groups)"
            )
        if count == 0 and metered:
            raise ValueError(
                f"A4: route group {name!r} has usage-plan and no authenticator; a key identifies and meters but does not authenticate. "
                f"Add {AUTHENTICATORS_TEXT}"
            )
        if count == 0:
            raise ValueError(f"A1: route group {name!r} has no authenticator; choose exactly one of {AUTHENTICATORS_TEXT}")

    def _check_public_and_abuse(self, metered):
        name = self.name
        if self.public and metered and not self.abuse_protection:
            raise ValueError(f"A4: public route group {name!r} may carry usage-plan only when declared as abuse protection (abuse_protection=True)")
        if self.abuse_protection and not self.public:
            raise ValueError(f"A4: abuse_protection applies only to a public group with usage-plan; route group {name!r} is not public")
        if self.public and self.abuse_protection and not metered:
            raise ValueError(f"A4: abuse_protection on route group {name!r} needs usage-plan; add it or drop abuse_protection")

    def _check_cognito(self, mechanisms):
        if AuthMechanism.COGNITO not in mechanisms:
            return
        pool = self.user_pool
        usable = pool.strip() != "" if isinstance(pool, str) else getattr(pool, "user_pool_id", None) is not None
        if not usable:
            raise ValueError(
                f"A3: route group {self.name!r} uses cognito and needs a user pool reference "
                "(a non-empty id or an object with user_pool_id); it never skips itself"
            )

    def _check_custom_authorizer(self, mechanisms):
        if AuthMechanism.CUSTOM_AUTHORIZER in mechanisms and not isinstance(self.authorizer, CustomAuthorizerSpec):
            raise ValueError(f"A6: route group {self.name!r} uses custom-authorizer and needs authorizer=CustomAuthorizerSpec(cache TTL, fail mode, identity sources)")

    def _check_metering(self, mechanisms, metered):
        name = self.name
        if not metered:
            if self.key_source is not None:
                raise ValueError(f"A5: route group {name!r} has a key_source and no usage-plan; add usage-plan or drop key_source")
            return
        if self.key_source is None:
            raise ValueError(f"A5: route group {name!r} has usage-plan and needs key_source, one of {[k.value for k in KeySource]}")
        if self.key_source is KeySource.AUTHORIZER and AuthMechanism.CUSTOM_AUTHORIZER not in mechanisms:
            raise ValueError(f"A5: key source authorizer needs custom-authorizer on route group {name!r}; use key source header instead")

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


def routes_overlap(a: str, b: str) -> bool:
    """True when some method and path could match both route patterns."""
    (am, ap), (bm, bp) = a.split(" ", 1), b.split(" ", 1)
    if "ANY" not in (am, bm) and am != bm:
        return False
    a_segs, a_open = _segments(ap)
    b_segs, b_open = _segments(bp)
    for x, y in zip(a_segs, b_segs):
        if x != y and not (_is_param(x) or _is_param(y)):
            return False
    if len(a_segs) == len(b_segs):
        return True
    shorter_open = a_open if len(a_segs) < len(b_segs) else b_open
    return shorter_open


def _segments(path: str):
    open_ended = path.endswith("/*")
    return path[:-2].split("/") if open_ended else path.split("/"), open_ended


def _is_param(segment: str) -> bool:
    return segment.startswith("{") and segment.endswith("}")
