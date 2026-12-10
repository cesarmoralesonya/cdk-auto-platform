from dataclasses import replace
from typing import Any, Optional

from aws_cdk import aws_apigateway as apigw

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, KeySource, RouteGroup


def _twin(group: RouteGroup) -> RouteGroup:
    """The same route group without its meter: what the authenticator strategy is built from."""
    if not group.is_metered:
        return group
    mechanisms = tuple(m for m in group.mechanisms if m is not AuthMechanism.USAGE_PLAN)
    return replace(group, mechanisms=mechanisms, key_source=None, abuse_protection=False)


def unmetered_spec(spec: AuthSpec) -> AuthSpec:
    """The AuthSpec to build the authenticator (Cognito or request authorizer) from: every group keeps its authenticator and loses its meter."""
    if not isinstance(spec, AuthSpec):
        raise ValueError("spec must be an AuthSpec")
    return AuthSpec(groups=tuple(_twin(g) for g in spec.groups))


def _single_key_source(metered: list) -> KeySource:
    sources = {g.key_source for g in metered}
    if len(sources) > 1:
        detail = ", ".join(f"{g.name!r} uses {g.key_source.name}" for g in metered)
        raise ValueError(f"an API has one key source for all its metered groups ({detail}); use the same key source on every metered group, or split the APIs")
    return sources.pop()


def _check_authorizer_pairing(inner: Any, source: KeySource, groups: list) -> None:
    if source is KeySource.AUTHORIZER and not isinstance(getattr(inner, "authorizer", None), apigw.RequestAuthorizer):
        names = ", ".join(repr(g.name) for g in groups)
        raise ValueError(
            f"key source AUTHORIZER needs the request authorizer (the custom authorizer of add-lambda-authorizer) to return the key, "
            f"and the strategy for {names} authenticates with something else; use KeySource.HEADER for these groups"
        )


class MeteredAuthorization:
    """The authorization strategy of an API whose groups are metered by usage plans.

    It wraps the authenticator strategy (Cognito or the request authorizer), which is built from ``unmetered_spec(spec)``, and
    keeps the full spec so ``RestApiPackage`` knows which groups require a key (A4, A9). The plan never authenticates: every
    protected method is still authenticated by the inner strategy.
    """

    def __init__(self, inner: Any, auth_spec: AuthSpec) -> None:
        if not isinstance(auth_spec, AuthSpec):
            raise ValueError("auth_spec must be an AuthSpec")
        if not (hasattr(inner, "method_options") and isinstance(getattr(inner, "auth_spec", None), AuthSpec)):
            raise ValueError("inner must be the authenticator strategy (Cognito or request authorizer) built from unmetered_spec(auth_spec)")
        metered = [g for g in auth_spec.groups if g.is_metered]
        if not metered:
            raise ValueError("auth_spec has no metered route group (usage-plan); a usage plan would limit nothing")
        self.key_source = _single_key_source(metered)
        _check_authorizer_pairing(inner, self.key_source, metered)
        if tuple(inner.auth_spec.groups) != tuple(unmetered_spec(auth_spec).groups):
            raise ValueError("the authenticator strategy was not built from the same groups as auth_spec; build it from unmetered_spec(auth_spec)")
        self.auth_spec = auth_spec
        self.authorizer: Optional[Any] = inner.authorizer
        self._inner = inner
        self._owner: Any = None

    def method_options(self, group: RouteGroup) -> apigw.MethodOptions:
        if group not in self.auth_spec.groups:
            raise ValueError(f"route group {group.name!r} is not part of the AuthSpec of this strategy")
        if group.public:
            return apigw.MethodOptions(authorization_type=apigw.AuthorizationType.NONE)
        return self._inner.method_options(_twin(group))

    def claim(self, owner: Any) -> None:
        """One usage plan package per API: a second one would attach a second set of plans to the same stage."""
        if self._owner is not None:
            raise ValueError("this API already has its usage plans; build one UsagePlans per API and put every tier in it")
        self._owner = owner
