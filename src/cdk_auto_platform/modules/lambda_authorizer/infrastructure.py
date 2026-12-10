import re
from typing import Any, Optional, Sequence

from aws_cdk import Duration
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as lambda_
from constructs import Construct

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, CustomAuthorizerSpec, FailMode, RouteGroup
from cdk_auto_platform.models.modules.pug_module import PugModule

MAX_REASON_LENGTH = 200
_SOURCE = re.compile(r"^(method\.request\.(header|querystring)\.[A-Za-z0-9_.\-]+|context\.[A-Za-z0-9_.\-]+|stageVariables\.[A-Za-z0-9_]+)$")
_LOGICAL_ID = re.compile(r"^[A-Za-z0-9]{1,255}$")
_PRINTABLE_LINE = re.compile(r"^[ -~]+$")


def _check_sources(sources: Any) -> None:
    if isinstance(sources, (str, bytes)):
        raise ValueError("identity_sources must be a sequence of strings, not a string")
    for source in sources:
        if not (isinstance(source, str) and _SOURCE.match(source)):
            raise ValueError(f"identity source {source!r} must be one API Gateway expression such as 'method.request.header.Authorization'")


def _check_reason(reason: Optional[str]) -> None:
    if reason is None:
        return
    text = reason if isinstance(reason, str) else ""
    if not text.strip() or len(text) > MAX_REASON_LENGTH or not _PRINTABLE_LINE.match(text):
        raise ValueError(f"open_reason must be one printable line of 1 to {MAX_REASON_LENGTH} characters")


def _check_name(name: Any) -> None:
    if name is not None and not (isinstance(name, str) and _PRINTABLE_LINE.match(name) and name.strip() and len(name) <= 128):
        raise ValueError(f"name must be one printable line of 1 to 128 characters, got {name!r}")


def _check_logical_id(logical_id: Any) -> None:
    if logical_id is not None and not (isinstance(logical_id, str) and _LOGICAL_ID.match(logical_id)):
        raise ValueError(f"logical_id must be alphanumeric, 1 to 255 characters, got {logical_id!r}")


def _check_groups(auth_spec: AuthSpec, decision: CustomAuthorizerSpec) -> None:
    """Every protected group must be this authorizer's, with the same decisions; nothing else is built here."""
    if not isinstance(auth_spec, AuthSpec):
        raise ValueError("auth_spec must be an AuthSpec")
    for group in auth_spec.groups:
        _check_group(group, decision)
    if not any(AuthMechanism.CUSTOM_AUTHORIZER in g.mechanisms for g in auth_spec.groups):
        raise ValueError("auth_spec has no route group that uses custom-authorizer; this strategy would protect nothing")


def _check_group(group: RouteGroup, decision: CustomAuthorizerSpec) -> None:
    if group.public:
        return
    if AuthMechanism.COGNITO in group.mechanisms:
        raise ValueError(f"route group {group.name!r} uses cognito; this strategy builds only the custom authorizer")
    if group.is_metered:
        raise ValueError(f"route group {group.name!r} uses usage-plan; metering is built by the usage plan change, not here")
    if group.authorizer != decision:
        raise ValueError(f"route group {group.name!r} declares an authorizer decision that differs from the parameters of this authorizer (TTL, fail mode, identity sources)")


def describe_fail_mode(decision: CustomAuthorizerSpec) -> str:
    if decision.fail_mode is FailMode.OPEN:
        return f"Fail mode: open. Reason: {decision.open_reason}. Bound: {decision.open_bound_seconds} seconds."
    return "Fail mode: closed."


class LambdaAuthorizerParams:
    """What the pug needs. Every decision is explicit; there is no default and no place to put a key or a secret."""

    def __init__(
        self,
        function: lambda_.IFunction,
        auth_spec: AuthSpec,
        cache_ttl_seconds: Optional[int] = None,
        fail_mode: Optional[str] = None,
        identity_sources: Sequence[str] = (),
        open_reason: Optional[str] = None,
        open_bound_seconds: Optional[int] = None,
        logical_id: Optional[str] = None,
        name: Optional[str] = None,
    ) -> None:
        if function is None:
            raise ValueError("function is required: the Lambda function that makes the decision")
        _check_sources(identity_sources)
        _check_reason(open_reason)
        _check_logical_id(logical_id)
        _check_name(name)
        self.decision = CustomAuthorizerSpec(
            cache_ttl_seconds=cache_ttl_seconds,
            fail_mode=fail_mode,
            identity_sources=identity_sources,
            open_reason=open_reason,
            open_bound_seconds=open_bound_seconds,
        )
        _check_groups(auth_spec, self.decision)
        self.function = function
        self.auth_spec = auth_spec
        self.logical_id = logical_id
        self.name = name


class LambdaAuthorizerPug(PugModule[apigw.RequestAuthorizer]):
    """A REQUEST authorizer backed by a function, as the authorization strategy of a REST API.

    The invoke permission CDK adds names this one authorizer as its source, so it does not grow with the methods.
    """

    def __init__(self, scope: Construct, params: LambdaAuthorizerParams) -> None:
        decision = params.decision
        authorizer = apigw.RequestAuthorizer(
            scope,
            "Authorizer",
            handler=params.function,
            identity_sources=list(decision.identity_sources),
            results_cache_ttl=Duration.seconds(decision.cache_ttl_seconds),
            authorizer_name=params.name,
        )
        self.description = describe_fail_mode(decision)
        resource = authorizer.node.default_child
        resource.add_metadata("FailMode", self.description)
        if params.logical_id:
            resource.override_logical_id(params.logical_id)
        self.auth_spec = params.auth_spec
        self.authorizer = authorizer
        super().__init__(authorizer)

    def method_options(self, group: RouteGroup) -> apigw.MethodOptions:
        if group not in self.auth_spec.groups:
            raise ValueError(f"route group {group.name!r} is not part of the AuthSpec of this authorizer")
        if group.public:
            raise ValueError(f"route group {group.name!r} is public; a public route carries no authorizer")
        return apigw.MethodOptions(authorizer=self.authorizer, authorization_type=apigw.AuthorizationType.CUSTOM)
