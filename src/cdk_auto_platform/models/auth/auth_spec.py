from dataclasses import dataclass
from typing import Sequence

from cdk_auto_platform.models.auth.route_group import RouteGroup


@dataclass(frozen=True)
class AuthSpec:
    """The authentication of one API: route groups, validated when built (A1 to A9)."""

    groups: Sequence[RouteGroup]

    def __post_init__(self):
        if isinstance(self.groups, (str, bytes)) or not self.groups:
            raise ValueError("A2: an API with no declared authentication is refused; declare at least one route group")
        groups = tuple(self.groups)
        if not all(isinstance(g, RouteGroup) for g in groups):
            raise ValueError("A2: groups must be RouteGroup instances")
        names = [g.name for g in groups]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"A1: duplicate group name {dupes}")
        seen = {}
        for g in groups:
            for r in g.routes:
                if r in seen:
                    raise ValueError(f"A1: route {r!r} is in more than one group ({seen[r]!r} and {g.name!r}); one authenticator per route")
                seen[r] = g.name
        object.__setattr__(self, "groups", groups)

    def group_for(self, method: str, path: str) -> RouteGroup:
        """The group that covers the route; raises and names the route when none does (A2)."""
        for g in self.groups:
            if g.matches(method, path):
                return g
        raise ValueError(f"A2: route {method.upper()} {path} is not covered by any route group; declare its authentication")

    def check_route(self, method: str, path: str) -> None:
        self.group_for(method, path)
