import pytest
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as lambda_

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, CustomAuthorizerSpec, RouteGroup, Throttle

ORIGIN = "https://app.example.com"


class StubAuthorization:
    """A stand-in strategy: IAM authorization stands for 'some authorization' without owning any mechanism."""

    def __init__(self, spec: AuthSpec, authorizer=None):
        self.auth_spec = spec
        self.authorizer = authorizer
        self.seen = []

    def method_options(self, group: RouteGroup) -> apigw.MethodOptions:
        self.seen.append(group.name)
        if self.authorizer is not None:
            return apigw.MethodOptions(authorizer=self.authorizer, authorization_type=apigw.AuthorizationType.CUSTOM)
        return apigw.MethodOptions(authorization_type=apigw.AuthorizationType.IAM)


def _protected(name: str, *routes: str) -> RouteGroup:
    return RouteGroup(
        name=name,
        routes=routes,
        mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,),
        authorizer=CustomAuthorizerSpec(cache_ttl_seconds=0, fail_mode="closed"),
    )


@pytest.fixture
def spec() -> AuthSpec:
    return AuthSpec(
        groups=(
            _protected("people", "ANY /orders/*", "ANY /billing/*", "POST /catalog/*"),
            RouteGroup(name="open", routes=("GET /catalog/*", "GET /legacy"), public=True),
        )
    )


@pytest.fixture
def strategy(spec) -> StubAuthorization:
    return StubAuthorization(spec)


@pytest.fixture
def fn(stack) -> lambda_.Function:
    return lambda_.Function(
        stack,
        "Handler",
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c): return 1"),
    )


@pytest.fixture
def throttle() -> Throttle:
    return Throttle(rate_limit=100, burst_limit=200)
