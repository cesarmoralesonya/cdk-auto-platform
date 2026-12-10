# region: primitives
from constructs import Construct

# endregion

# region: iden-q-auto-platform
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.stacks.serverless.concern_stack.component import ServerlessConcernStack

# endregion


class ObservabilityStack(ServerlessConcernStack):
    """Base stack of the observability concern. It creates nothing: a product subclasses it and adds its resources."""

    def __init__(self, scope: Construct, stack_id: str, *, tenant: TenantBase, **kwargs):
        super().__init__(scope, stack_id, tenant=tenant, **kwargs)
