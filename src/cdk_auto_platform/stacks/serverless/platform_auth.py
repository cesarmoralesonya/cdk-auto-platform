from dataclasses import dataclass, replace
from typing import Any, Optional

from aws_cdk import Stack

from cdk_auto_platform.models.auth import AuthSpec, CustomAuthorizerSpec
from cdk_auto_platform.modules.cognito_authorizer import CognitoAuthorizerParams, CognitoAuthorizerPug
from cdk_auto_platform.modules.lambda_authorizer.infrastructure import LambdaAuthorizerParams, LambdaAuthorizerPug
from cdk_auto_platform.packages.usage_plans import MeteredAuthorization, unmetered_spec
from cdk_auto_platform.stacks.serverless.platform_settings import AuthWiring

COGNITO, CUSTOM = "cognito", "custom-authorizer"


def _revalidated(spec: AuthSpec) -> AuthSpec:
    """Build every group and the spec again: a frozen declaration can still be changed with object.__setattr__."""
    return AuthSpec(groups=tuple(replace(g) for g in spec.groups))


def _protected(spec: AuthSpec) -> list:
    return [g for g in spec.groups if not g.public]


def _kinds(spec: AuthSpec) -> set:
    return {g.authenticator for g in _protected(spec)}


def _require(present: bool, argument: str, why: str) -> None:
    if not present:
        raise ValueError(f"{argument} is required {why}")


def _refuse_unused(wiring: AuthWiring, kinds: set, metered: bool) -> None:
    unused = [
        ("authorizer_function", wiring.authorizer_function is not None, CUSTOM in kinds),
        ("authorizer_name", wiring.authorizer_name is not None, CUSTOM in kinds),
        ("cognito_identity_source", wiring.cognito_identity_source is not None, COGNITO in kinds),
        ("cognito_cache_ttl_seconds", wiring.cognito_cache_ttl_seconds is not None, COGNITO in kinds),
        ("tiers", bool(wiring.tiers), metered),
    ]
    for argument, given, used in unused:
        if given and not used:
            raise ValueError(f"{argument} was given but the declared authentication does not use it; remove it so nothing is silently ignored")


def _check_kinds(spec: AuthSpec) -> str:
    kinds = _kinds(spec)
    if not kinds:
        raise ValueError(
            "the declared authentication has no authenticator to build: only public route groups. Declare a route group "
            "with cognito or custom-authorizer; a public route is a route list on the API, not an authentication"
        )
    if len(kinds) > 1:
        raise ValueError(
            f"the declared authentication mixes {sorted(kinds)}; this version builds one authenticator per API. "
            "Declare one mechanism, or build the API by hand with RestApiPackage (A7 allows two planes on different groups)"
        )
    return kinds.pop()


def _decision(spec: AuthSpec) -> Optional[CustomAuthorizerSpec]:
    decisions = {g.authorizer for g in spec.groups if g.authorizer is not None}
    if len(decisions) > 1:
        raise ValueError("every custom-authorizer group must carry the same authorizer decision (TTL, fail mode, identity sources): one authorizer is built per API")
    return decisions.pop() if decisions else None


def _pool(spec: AuthSpec) -> Any:
    return next(g.user_pool for g in spec.groups if g.user_pool is not None)


@dataclass(frozen=True)
class AuthPlan:
    """The authentication of one API, checked against its wiring before any resource exists."""

    spec: AuthSpec
    unmetered: AuthSpec
    wiring: AuthWiring
    kind: str
    metered: bool
    decision: Optional[CustomAuthorizerSpec]
    cognito: Optional[CognitoAuthorizerParams]

    def strategy(self, scope: Stack) -> Any:
        """The RouteAuthorization of the API, built in the api stack. Metered groups wrap it with the usage plan meter."""
        inner = CognitoAuthorizerPug(scope, self.cognito) if self.kind == COGNITO else self._request_authorizer(scope)
        return MeteredAuthorization(inner, self.spec) if self.metered else inner

    def _request_authorizer(self, scope: Stack) -> LambdaAuthorizerPug:
        d = self.decision
        params = LambdaAuthorizerParams(
            function=self.wiring.authorizer_function(scope),
            auth_spec=self.unmetered,
            cache_ttl_seconds=d.cache_ttl_seconds,
            fail_mode=d.fail_mode.value,
            identity_sources=d.identity_sources,
            open_reason=d.open_reason,
            open_bound_seconds=d.open_bound_seconds,
            name=self.wiring.authorizer_name,
        )
        return LambdaAuthorizerPug(scope, params)


def _cognito_params(spec: AuthSpec, wiring: AuthWiring) -> CognitoAuthorizerParams:
    _require(wiring.cognito_identity_source is not None, "cognito_identity_source", "for a cognito group: it is the cache key")
    _require(wiring.cognito_cache_ttl_seconds is not None, "cognito_cache_ttl_seconds", "for a cognito group: a cached allow outlives a revocation by it")
    return CognitoAuthorizerParams(
        auth_spec=spec,
        user_pool=_pool(spec),
        identity_source=wiring.cognito_identity_source,
        cache_ttl_seconds=wiring.cognito_cache_ttl_seconds,
    )


def plan_auth(spec: Any, wiring: Any) -> AuthPlan:
    """Check the declaration and its wiring and return the plan; raises before any resource is built."""
    if not isinstance(spec, AuthSpec):
        raise ValueError(f"the architecture auth must be an AuthSpec, got {spec!r}")
    spec = _revalidated(spec)
    if not isinstance(wiring, AuthWiring):
        raise ValueError("auth must be an AuthWiring")
    kind = _check_kinds(spec)
    metered = any(g.is_metered for g in spec.groups)
    _refuse_unused(wiring, _kinds(spec), metered)
    if metered:
        _require(bool(wiring.tiers), "tiers", "for a metered group: a plan with no tier limits nothing")
    unmetered = unmetered_spec(spec)
    if kind == CUSTOM:
        _require(callable(wiring.authorizer_function), "authorizer_function", "for a custom-authorizer group: it builds the function that decides, in the api stack")
    cognito = _cognito_params(unmetered, wiring) if kind == COGNITO else None
    return AuthPlan(spec, unmetered, wiring, kind, metered, _decision(spec), cognito)

