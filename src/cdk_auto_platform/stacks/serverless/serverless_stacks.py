# region: primitives
from typing import Iterable, Mapping, Optional, Union

# endregion

# region: aws-cdk
from aws_cdk import App, Stack

# endregion

# region: iden-q-auto-platform
from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.packages.deterministic_references.names import deterministic_name
from cdk_auto_platform.stacks.serverless.api_stack.component import ApiStack
from cdk_auto_platform.stacks.serverless.compute_stack.component import ComputeStack
from cdk_auto_platform.stacks.serverless.messaging_stack.component import MessagingStack
from cdk_auto_platform.stacks.serverless.observability_stack.component import ObservabilityStack
from cdk_auto_platform.stacks.serverless.persistence_stack.component import PersistenceStack

# endregion

Concern = Union[ServerlessConcern, str]

_BASES = {
    ServerlessConcern.PERSISTENCE: PersistenceStack,
    ServerlessConcern.MESSAGING: MessagingStack,
    ServerlessConcern.COMPUTE: ComputeStack,
    ServerlessConcern.API: ApiStack,
    ServerlessConcern.OBSERVABILITY: ObservabilityStack,
}

# concern -> the concerns it is deployed after, when they are requested
_AFTER = {
    ServerlessConcern.COMPUTE: (ServerlessConcern.PERSISTENCE, ServerlessConcern.MESSAGING),
    ServerlessConcern.API: (ServerlessConcern.COMPUTE,),
}

# concern -> the concerns it cannot exist without
_REQUIRES = {
    ServerlessConcern.API: (ServerlessConcern.COMPUTE,),
}


class ServerlessStacks:
    @staticmethod
    def build(
        app: App,
        tenant: TenantBase,
        concerns: Iterable[Concern],
        *,
        stack_ids: Optional[Mapping[Concern, str]] = None,
        stack_types: Optional[Mapping[Concern, type]] = None,
    ) -> dict[ServerlessConcern, Stack]:
        """Create one stack per requested concern, in dependency order, and none for the others.

        The order is fixed: compute is deployed after persistence and messaging, api after compute, and
        observability is independent. Stacks depend on each other only to order deployment; they reference each
        other by deterministic name, never by export. Nothing is added to the app when the request is invalid.

        stack_ids keeps the ids an adopter already deployed (default: the deterministic tenant name plus the
        concern). stack_types supplies a subclass of the base class of a concern, where the product adds resources.
        """
        if isinstance(concerns, (str, bytes)):
            raise ValueError(f"concerns must be a list of concern names, not the string {concerns!r}.")
        requested = {ServerlessConcern.parse(c) for c in concerns}
        if not requested:
            raise ValueError(f"Request at least one concern. Valid concerns: {[c.value for c in ServerlessConcern]}.")
        for concern in ServerlessConcern:
            missing = [m for m in _REQUIRES.get(concern, ()) if concern in requested and m not in requested]
            if missing:
                raise ValueError(
                    f"The {concern.value} concern needs the {', '.join(m.value for m in missing)} concern, "
                    f"which was not requested. Add {missing[0].value} to the request."
                )
        ids = ServerlessStacks._by_concern(stack_ids, requested, "stack_ids")
        types = ServerlessStacks._by_concern(stack_types, requested, "stack_types")
        for concern, stack_type in types.items():
            if not (isinstance(stack_type, type) and issubclass(stack_type, _BASES[concern])):
                raise ValueError(f"The stack type for {concern.value} must subclass {_BASES[concern].__name__}.")

        tenant_parts = (tenant.company, tenant.product.value, tenant.environment.value)
        built: dict[ServerlessConcern, Stack] = {}
        for concern in ServerlessConcern:  # the declaration order is the build order
            if concern not in requested:
                continue
            stack_id = ids.get(concern) or deterministic_name(tenant_parts, concern.value, max_length=128)
            built[concern] = types.get(concern, _BASES[concern])(app, stack_id, tenant=tenant)
        for concern, stack in built.items():
            for before in _AFTER.get(concern, ()):
                if before in built:
                    stack.add_dependency(built[before])
        return built

    @staticmethod
    def _by_concern(values: Optional[Mapping[Concern, object]], requested: set, what: str) -> dict:
        parsed = {ServerlessConcern.parse(k): v for k, v in (values or {}).items()}
        extra = sorted(c.value for c in parsed if c not in requested)
        if extra:
            raise ValueError(f"{what} names concerns that were not requested: {extra}. Request them or remove them.")
        return parsed
