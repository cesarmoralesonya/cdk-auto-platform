from typing import Any, Optional, Protocol, runtime_checkable

from aws_cdk import aws_apigateway as apigw

from cdk_auto_platform.models.auth import AuthSpec, RouteGroup


@runtime_checkable
class RouteAuthorization(Protocol):
    """The authorization strategy of one REST API.

    auth_spec declares which route groups exist and which are public. method_options returns the API Gateway
    options (authorizer, authorization type, key requirement) every method of that group carries. authorizer is the
    API Gateway authorizer the strategy builds, or None when the strategy builds none, and lets an adopter keep its
    logical id. The mechanisms (Cognito, request authorizer, usage plans) are strategies built by their own changes.
    """

    auth_spec: AuthSpec
    authorizer: Optional[Any]

    def method_options(self, group: RouteGroup) -> apigw.MethodOptions: ...


def require_authorization(authorization: Any) -> RouteAuthorization:
    """Return the strategy or raise: an API with no authorization is never built (fail closed)."""
    if authorization is None:
        raise ValueError(
            "RestApiPackage refuses an API with no authorization: pass authorization=<a RouteAuthorization strategy>. "
            "Routes that need no authentication are declared in the public lists, never by leaving this out."
        )
    if not isinstance(authorization, RouteAuthorization) or not isinstance(authorization.auth_spec, AuthSpec):
        raise ValueError("authorization must implement RouteAuthorization: an auth_spec (AuthSpec), an authorizer and method_options(group).")
    return authorization
