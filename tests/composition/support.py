"""One fixture for the whole interchangeability matrix: a tenant, the wiring, and the cells built from the auth model."""
from dataclasses import dataclass, replace
from enum import Enum
from typing import Optional, Sequence

from aws_cdk import App, Duration, Stack
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Template

from cdk_auto_platform.models.auth import (
    AuthSpec,
    CustomAuthorizerSpec,
    PlanTier,
    QuotaPeriod,
    RouteGroup,
    Throttle,
    all_valid_combinations,
)
from cdk_auto_platform.models.blueprints.serverless_blueprint import ServerlessBlueprint
from cdk_auto_platform.models.events.consumer_spec import ConsumerSpec
from cdk_auto_platform.models.stacks.serverless_architecture import ServerlessArchitecture
from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from cdk_auto_platform.models.tenants.infrastructure_types import InfrastructureTypes
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.packages.deterministic_references.grants import grant_invoke_account_scoped
from cdk_auto_platform.packages.deterministic_references.names import ssm_parameter_name
from cdk_auto_platform.packages.deterministic_references.ssm_handoff import SsmArnPublisher, SsmArnReader
from cdk_auto_platform.packages.domain_events import DomainEvents
from cdk_auto_platform.stacks.serverless.platform_builder import ServerlessPlatform, ServerlessPlatformBuilder
from cdk_auto_platform.stacks.serverless.platform_settings import ApiOptions, AuthWiring

POOL_ID = "eu-west-1_Example"
IDENTITY_SOURCE = "method.request.header.Authorization"
DECISION = CustomAuthorizerSpec(cache_ttl_seconds=300, fail_mode="closed", identity_sources=(IDENTITY_SOURCE,))
ROUTES = ("ANY /orders/*",)
GOLD = PlanTier(name="gold", rate_limit=50, burst_limit=100, quota_limit=100000, quota_period=QuotaPeriod.MONTH)
STYLES = ("synchronous", "event_driven")
# The three authentication columns of the matrix in 03-architecture-fit.md.
MATRIX_AUTH = ("cognito", "custom-authorizer", "custom-authorizer+usage-plan-authorizer")
PARTS = ("acme", "shop", "dev")


class Product(Enum):
    SHOP = "shop"


def tenant(style: Optional[str] = "synchronous", auth: Optional[AuthSpec] = None, **blueprint) -> TenantBase:
    architecture = None if style is None else ServerlessArchitecture(style=style, auth=auth or spec_for("cognito"))
    return TenantBase(
        company="acme",
        product=Product.SHOP,
        principal_dns="example.com",
        infrastructure_type=InfrastructureTypes.SERVERLESS,
        aws_account="111111111111",
        aws_region="eu-west-1",
        serverless_blueprint=ServerlessBlueprint("single", architecture=architecture, **blueprint),
    ).dev()


def group_named(name: str) -> RouteGroup:
    """One group of the model's own list of valid combinations, moved onto the routes of the fixture."""
    group = next(g for g in all_valid_combinations(POOL_ID, DECISION) if g.name == name)
    return replace(group, routes=ROUTES)


def spec_for(name: str, *extra: RouteGroup) -> AuthSpec:
    return AuthSpec(groups=(group_named(name), *extra))


def public_group() -> RouteGroup:
    return RouteGroup(name="open", routes=("GET /catalog/*",), public=True)


def authorizer_function(stack: Stack) -> lambda_.IFunction:
    return lambda_.Function(
        stack, "AuthFn", runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler", code=lambda_.Code.from_inline("def handler(e, c): return 1")
    )


def wiring(spec: AuthSpec) -> AuthWiring:
    needs_function = any(g.authorizer is not None for g in spec.groups)
    needs_pool = any(g.user_pool is not None for g in spec.groups)
    return AuthWiring(
        authorizer_function=authorizer_function if needs_function else None,
        cognito_identity_source=IDENTITY_SOURCE if needs_pool else None,
        cognito_cache_ttl_seconds=0 if needs_pool else None,
        tiers=(GOLD,) if any(g.is_metered for g in spec.groups) else (),
    )


def api_options(spec: AuthSpec, **overrides) -> ApiOptions:
    public = any(g.public for g in spec.groups)
    values = dict(
        stage_name="prod",
        stage_throttle=Throttle(rate_limit=100, burst_limit=200),
        allow_origin="https://app.example.com",
        public_queries=("catalog",) if public else (),
    )
    values.update(overrides)
    return ApiOptions(**values)


def build(app: App, style: Optional[str], spec: AuthSpec, **kwargs) -> ServerlessPlatform:
    return ServerlessPlatformBuilder.build(
        app, tenant(style, spec), api=kwargs.pop("api", api_options(spec)), auth=kwargs.pop("auth", wiring(spec)), **kwargs
    )


def enrol_orders(platform: ServerlessPlatform) -> lambda_.IFunction:
    """A feature whose functions live in the compute stack, reached from the API stack by name and never by export."""
    compute, api_stack = platform.stacks[ServerlessConcern.COMPUTE], platform.stacks[ServerlessConcern.API]
    functions = {}
    for kind in ("commands", "queries"):
        fn = lambda_.Function(
            compute,
            f"Orders{kind.title()}",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="index.handler",
            code=lambda_.Code.from_inline("def handler(e, c): return 1"),
        )
        grant_invoke_account_scoped(fn)
        path = ssm_parameter_name(PARTS, "fn-arn", f"orders-{kind}")
        SsmArnPublisher(compute, f"Orders{kind.title()}Arn", parameter_name=path, value=fn.function_arn)
        arn = SsmArnReader(api_stack, f"Orders{kind.title()}Arn", parameter_name=path).value
        functions[kind] = lambda_.Function.from_function_arn(api_stack, f"Orders{kind.title()}Ref", arn)
    platform.api.enrol_feature("orders", commands=functions["commands"], queries=functions["queries"])
    return functions["commands"]


def add_consumer(platform: ServerlessPlatform) -> DomainEvents:
    spec = ConsumerSpec(name="billing", event_types=("order.created",), max_receive_count=5, batch_size=10, visibility_timeout=Duration.seconds(60))
    return DomainEvents(platform.stacks[ServerlessConcern.MESSAGING], "Events", event_type_attribute="event_type", consumers=[spec])


@dataclass
class Cell:
    style: str
    auth: str
    app: App
    platform: ServerlessPlatform

    def template(self, concern: ServerlessConcern) -> Template:
        return Template.from_stack(self.platform.stacks[concern])


def build_cell(style: str, auth: str, *extra: RouteGroup) -> Cell:
    app = App()
    spec = spec_for(auth, *extra)
    platform = build(app, style, spec)
    enrol_orders(platform)
    return Cell(style=style, auth=auth, app=app, platform=platform)


def synth_all(cell: Cell) -> Sequence[Template]:
    return [Template.from_stack(s) for s in cell.platform.stacks.values()]
