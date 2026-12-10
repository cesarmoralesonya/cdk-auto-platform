from dataclasses import dataclass
from typing import Any, Optional

from aws_cdk import Annotations, Duration
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_cognito as cognito
from constructs import Construct

from cdk_auto_platform.models.auth import MAX_AUTHORIZER_CACHE_TTL_SECONDS, AuthMechanism, AuthSpec, RouteGroup
from cdk_auto_platform.models.modules.pug_module import PugModule

_EXAMPLE = (
    "CognitoAuthorizerParams(auth_spec=spec, user_pool=<a UserPool construct or a non-empty pool id>, "
    'identity_source="method.request.header.Authorization", cache_ttl_seconds=<0 to 3600>)'
)
_CONSTRUCT_ID = "CognitoAuthorizer"


def _refuse(argument: str, problem: str) -> ValueError:
    return ValueError(f"{argument}: {problem}. Build it as {_EXAMPLE}")


def _check_pool(pool: Any) -> None:
    if isinstance(pool, str):
        if not pool or pool != pool.strip():
            raise _refuse("user_pool", "the pool id is empty or has surrounding whitespace; a missing pool never deploys an open API")
        return
    if not (isinstance(pool, Construct) and getattr(pool, "user_pool_arn", None) is not None):
        raise _refuse("user_pool", f"a user pool is required (a UserPool construct or a pool id), got {pool!r}; the authorizer never skips itself")


def _check_identity_source(source: Any) -> None:
    if not isinstance(source, str) or not source.strip():
        raise _refuse("identity_source", f"a non-empty identity source is required, got {source!r}; it is the cache key")


def _check_ttl(ttl: Any) -> None:
    if isinstance(ttl, bool) or not isinstance(ttl, int):
        raise _refuse("cache_ttl_seconds", f"an integer from 0 to {MAX_AUTHORIZER_CACHE_TTL_SECONDS} is required, got {ttl!r}; a cached allow outlives a revocation by the TTL")
    if ttl < 0 or ttl > MAX_AUTHORIZER_CACHE_TTL_SECONDS:
        raise _refuse("cache_ttl_seconds", f"{ttl} is outside 0 to {MAX_AUTHORIZER_CACHE_TTL_SECONDS}; the maximum is {MAX_AUTHORIZER_CACHE_TTL_SECONDS} seconds and cannot be raised")


def _same_pool(declared: Any, bound: Any) -> bool:
    """Two ids are equal as text and two constructs only when identical. An id against a construct cannot be compared at synth."""
    if isinstance(declared, str) and isinstance(bound, str):
        return declared == bound
    if isinstance(declared, str) or isinstance(bound, str):
        return True
    return declared is bound


def _check_group(group: RouteGroup, pool: Any) -> None:
    if group.public:
        return
    if AuthMechanism.COGNITO not in group.mechanisms:
        raise _refuse("auth_spec", f"route group {group.name!r} is protected by {group.authenticator}, which this strategy does not build")
    if group.is_metered:
        raise _refuse("auth_spec", f"route group {group.name!r} is metered with a usage plan; this strategy authenticates only")
    if not _same_pool(group.user_pool, pool):
        raise _refuse("auth_spec", f"route group {group.name!r} declares another user pool than the one bound here; a token from a pool the group did not name must not pass")


def _check_spec(spec: Any, pool: Any) -> None:
    if not isinstance(spec, AuthSpec):
        raise _refuse("auth_spec", "an AuthSpec is required")
    for group in spec.groups:
        _check_group(group, pool)
    if not any(not g.public for g in spec.groups):
        raise _refuse("auth_spec", "no route group uses cognito, so this strategy would build an authorizer nothing references")


@dataclass(frozen=True)
class CognitoAuthorizerParams:
    """What the pug needs. Nothing has a usable default: the pool, the identity source and the cache TTL are the consumer's decisions."""

    auth_spec: Optional[AuthSpec] = None
    user_pool: Any = None
    identity_source: Optional[str] = None
    cache_ttl_seconds: Optional[int] = None
    authorizer_logical_id: Optional[str] = None

    def __post_init__(self) -> None:
        _check_pool(self.user_pool)
        _check_identity_source(self.identity_source)
        _check_ttl(self.cache_ttl_seconds)
        _check_spec(self.auth_spec, self.user_pool)


def _bind_pool(scope: Construct, pool: Any) -> cognito.IUserPool:
    if isinstance(pool, str):
        return cognito.UserPool.from_user_pool_id(scope, f"{_CONSTRUCT_ID}Pool", pool)
    return pool


def _announce_cache(authorizer: apigw.CognitoUserPoolsAuthorizer, ttl: int) -> None:
    if ttl > 0:
        Annotations.of(authorizer).add_info(f"Cognito authorizer cache: a cached allow outlives a revoked or expired session by up to {ttl} seconds.")


class CognitoAuthorizerPug(PugModule[apigw.CognitoUserPoolsAuthorizer]):
    """The managed user pool authorizer as a RouteAuthorization strategy that cannot exist without a pool."""

    def __init__(self, scope: Construct, params: CognitoAuthorizerParams) -> None:
        if not isinstance(params, CognitoAuthorizerParams):
            raise _refuse("params", "a CognitoAuthorizerParams is required")
        authorizer = apigw.CognitoUserPoolsAuthorizer(
            scope,
            _CONSTRUCT_ID,
            cognito_user_pools=[_bind_pool(scope, params.user_pool)],
            identity_source=params.identity_source,
            results_cache_ttl=Duration.seconds(params.cache_ttl_seconds),
        )
        if params.authorizer_logical_id:
            authorizer.node.default_child.override_logical_id(params.authorizer_logical_id)
        _announce_cache(authorizer, params.cache_ttl_seconds)
        self.auth_spec = params.auth_spec
        self.authorizer = authorizer
        super().__init__(authorizer)

    def method_options(self, group: RouteGroup) -> apigw.MethodOptions:
        """Public groups carry no authorizer; a group this strategy does not authenticate raises instead of passing open."""
        if group.public:
            return apigw.MethodOptions(authorization_type=apigw.AuthorizationType.NONE)
        _check_group(group, group.user_pool)
        return apigw.MethodOptions(authorizer=self.authorizer, authorization_type=apigw.AuthorizationType.COGNITO)
