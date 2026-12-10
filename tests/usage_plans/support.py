"""Builders shared by the usage plan tests: one metered API, one open group, an authorizer, and the plans."""
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence

from aws_cdk import App, Environment, Stack
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Template

from cdk_auto_platform.models.auth import (
    AuthMechanism,
    AuthSpec,
    CustomAuthorizerSpec,
    KeySource,
    PlanTier,
    QuotaPeriod,
    RouteGroup,
    Throttle,
)
from cdk_auto_platform.modules.cognito_authorizer import CognitoAuthorizerParams, CognitoAuthorizerPug
from cdk_auto_platform.modules.lambda_authorizer.infrastructure import LambdaAuthorizerParams, LambdaAuthorizerPug
from cdk_auto_platform.packages.rest_api import RestApiPackage
from cdk_auto_platform.packages.usage_plans import MeteredAuthorization, UsagePlans, unmetered_spec

ORIGIN = "https://app.example.com"
DECISION = {"cache_ttl_seconds": 0, "fail_mode": "closed"}
POOL_ID = "eu-west-1_Example"
GOLD = PlanTier(name="gold", rate_limit=50, burst_limit=100, quota_limit=100000, quota_period=QuotaPeriod.MONTH)
BASIC = PlanTier(name="basic", rate_limit=5, burst_limit=10, quota_limit=1000, quota_period=QuotaPeriod.DAY)
# A string that looks like an API Gateway key value: 20 to 128 letters and digits, nothing else.
KEY_VALUE_SHAPE = re.compile(r"^[A-Za-z0-9]{20,128}$")


def new_stack() -> Stack:
    return Stack(App(), "MeteredStack", env=Environment(account="111111111111", region="eu-west-1"))


def function(stack: Stack, name: str) -> lambda_.Function:
    return lambda_.Function(
        stack, name, runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler", code=lambda_.Code.from_inline("def handler(e, c): return 1")
    )


def metered_group(source: KeySource = KeySource.AUTHORIZER, name: str = "partners", routes: Sequence[str] = ("ANY /orders/*",)) -> RouteGroup:
    return RouteGroup(
        name=name,
        routes=tuple(routes),
        mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER, AuthMechanism.USAGE_PLAN),
        key_source=source,
        authorizer=CustomAuthorizerSpec(**DECISION),
    )


def open_group() -> RouteGroup:
    return RouteGroup(name="open", routes=("GET /catalog/*",), public=True)


def abuse_group() -> RouteGroup:
    return RouteGroup(
        name="abuse", routes=("GET /search/*",), mechanisms=(AuthMechanism.USAGE_PLAN,), public=True, abuse_protection=True, key_source=KeySource.HEADER
    )


def lambda_authorizer(stack: Stack, spec: AuthSpec) -> LambdaAuthorizerPug:
    return LambdaAuthorizerPug(stack, LambdaAuthorizerParams(function=function(stack, "AuthFn"), auth_spec=unmetered_spec(spec), **DECISION))


@dataclass
class Built:
    stack: Stack
    api: RestApiPackage
    plans: UsagePlans
    strategy: MeteredAuthorization

    def template(self) -> Template:
        return Template.from_stack(self.stack)


def build(
    groups: Optional[Sequence[RouteGroup]] = None,
    tiers: Sequence[PlanTier] = (GOLD, BASIC),
    features: Sequence[str] = ("orders",),
    public_queries: Sequence[str] = ("catalog",),
) -> Built:
    stack = new_stack()
    spec = AuthSpec(groups=tuple(groups or (metered_group(), open_group())))
    strategy = MeteredAuthorization(lambda_authorizer(stack, spec), spec)
    api = RestApiPackage(
        stack,
        "Rest",
        stage_name="prod",
        stage_throttle=Throttle(rate_limit=100, burst_limit=200),
        authorization=strategy,
        allow_origin=ORIGIN,
        public_queries=list(public_queries),
    )
    for feature in features:
        api.enrol_feature(feature, commands=function(stack, f"C{feature}"), queries=function(stack, f"Q{feature}"))
    for feature in public_queries:
        api.enrol_feature(feature, queries=function(stack, f"Q{feature}"))
    return Built(stack=stack, api=api, plans=UsagePlans(stack, "Plans", api=api, tiers=tiers), strategy=strategy)


def resources(built: Built, kind: str) -> Dict[str, Any]:
    return built.template().find_resources(kind)


def leaf_strings(node: Any):
    """Every string value of a template except logical id targets (Ref, GetAtt, DependsOn) and generated resource names (Name)."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for key, value in node.items():
            if key in ("Ref", "Fn::GetAtt", "DependsOn", "Name"):
                continue
            yield from leaf_strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from leaf_strings(value)


def cognito_pug(stack: Stack, spec: AuthSpec) -> CognitoAuthorizerPug:
    return CognitoAuthorizerPug(
        stack,
        CognitoAuthorizerParams(auth_spec=unmetered_spec(spec), user_pool=POOL_ID, identity_source="method.request.header.Authorization", cache_ttl_seconds=0),
    )
