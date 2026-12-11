from dataclasses import dataclass
from typing import Any, Mapping, Optional

from aws_cdk import App, Stack

from cdk_auto_platform.models.limits.serverless_limits import ServerlessAssumptions
from cdk_auto_platform.models.limits.serverless_workload import ServerlessWorkload
from cdk_auto_platform.models.stacks.serverless_architecture import ServerlessArchitecture
from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.packages.rest_api import RestApiPackage
from cdk_auto_platform.packages.serverless_limits.envelope_report import report_serverless_envelope
from cdk_auto_platform.packages.serverless_limits.report import report_serverless_limits
from cdk_auto_platform.packages.usage_plans import UsagePlans
from cdk_auto_platform.stacks.serverless.platform_auth import AuthPlan, plan_auth
from cdk_auto_platform.stacks.serverless.platform_settings import ApiOptions, AuthWiring, concerns_for
from cdk_auto_platform.stacks.serverless.serverless_stacks import ServerlessStacks


@dataclass(frozen=True)
class ServerlessPlatform:
    """What the builder made: the declaration, one stack per concern, the API and its usage plans when metered."""

    architecture: ServerlessArchitecture
    stacks: Mapping[ServerlessConcern, Stack]
    api: RestApiPackage
    usage_plans: Optional[UsagePlans]


def _architecture(tenant: TenantBase) -> ServerlessArchitecture:
    try:
        architecture = tenant.serverless_blueprint.architecture
    except ValueError:
        architecture = None
    if architecture is None:
        raise ValueError(
            "The tenant has no architecture: pass ServerlessBlueprint(..., architecture=ServerlessArchitecture(style, auth)). "
            "The builder never guesses a style or an authentication."
        )
    if not isinstance(architecture, ServerlessArchitecture):
        raise ValueError("architecture must be a ServerlessArchitecture")
    # A frozen declaration can still be changed with object.__setattr__: validate it again and use the normalised copy.
    return ServerlessArchitecture(style=architecture.style, auth=architecture.auth)


def _check_inputs(api: Any, auth: Any) -> None:
    if not isinstance(api, ApiOptions):
        raise ValueError("api must be an ApiOptions")
    if not isinstance(auth, AuthWiring):
        raise ValueError("auth must be an AuthWiring")


class ServerlessPlatformBuilder:
    """Builds a serverless platform from the declaration on the blueprint: the second layer on top of the packages.

    It only composes public pieces: the stack layout, the REST API with the strategy the declared authentication
    needs (Cognito or the request authorizer, with usage plans when a group is metered) and the limits report.
    It builds no function, table or queue: the consumer adds those to the returned stacks, and a function in the
    compute stack reaches the API by name (see docs/stack-pattern.md), never by export.
    """

    @staticmethod
    def build(
        app: App,
        tenant: TenantBase,
        *,
        api: ApiOptions,
        auth: AuthWiring,
        stack_ids: Optional[Mapping] = None,
        stack_types: Optional[Mapping] = None,
        limits_assumptions: Optional[ServerlessAssumptions] = None,
        workload: Optional[ServerlessWorkload] = None,
    ) -> ServerlessPlatform:
        """Create the concerns of the style and wire the API. A refusal leaves the app exactly as it was.

        With a `workload` the envelope of that declaration is reported instead of the reference workload, and a workload
        above a limit it does not raise is refused. `workload` and `limits_assumptions` are alternatives.
        """
        architecture = _architecture(tenant)
        _check_inputs(api, auth)
        if workload is not None and not isinstance(workload, ServerlessWorkload):
            raise ValueError("workload must be a ServerlessWorkload")
        if workload is not None and limits_assumptions is not None:
            raise ValueError("pass either workload or limits_assumptions, not both: the envelope replaces the reference report")
        plan = plan_auth(architecture.auth, auth)
        existing = {child.node.id for child in app.node.children}
        try:
            stacks = ServerlessStacks.build(app, tenant, concerns_for(architecture.style), stack_ids=stack_ids, stack_types=stack_types)
            platform = ServerlessPlatformBuilder._wire(architecture, stacks, plan, api)
            if workload is None:
                report_serverless_limits(stacks[ServerlessConcern.API], limits_assumptions)
            else:
                report_serverless_envelope(stacks[ServerlessConcern.API], workload)
        except Exception:
            for child in [c for c in app.node.children if c.node.id not in existing]:
                app.node.try_remove_child(child.node.id)
            raise
        return platform

    @staticmethod
    def _wire(architecture: ServerlessArchitecture, stacks: Mapping, plan: AuthPlan, api: ApiOptions) -> ServerlessPlatform:
        api_stack = stacks[ServerlessConcern.API]
        rest = RestApiPackage(api_stack, api.construct_id, authorization=plan.strategy(api_stack), **api.rest_api_arguments())
        plans = UsagePlans(api_stack, api.usage_plans_construct_id, api=rest, tiers=plan.wiring.tiers) if plan.metered else None
        return ServerlessPlatform(architecture=architecture, stacks=stacks, api=rest, usage_plans=plans)
