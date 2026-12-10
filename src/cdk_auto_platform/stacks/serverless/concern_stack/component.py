# region: primitives
import jsii
from constructs import Construct, IValidation

# endregion

# region: aws-cdk
from aws_cdk import CfnOutput, Environment, Stack

# endregion

# region: iden-q-auto-platform
from cdk_auto_platform.build.tag_rules_builder import TagRulesBuilder
from cdk_auto_platform.models.tenants.tenant_base import TenantBase

# endregion


@jsii.implements(IValidation)
class _NoExportsValidation:
    def __init__(self, stack: Stack):
        self._stack = stack

    def validate(self):
        return [
            f"Output '{node.node.path}' declares the export name '{node.export_name}'. Stacks of the serverless "
            "layout reference each other by deterministic name, never by CloudFormation export."
            for node in self._stack.node.find_all()
            if isinstance(node, CfnOutput) and node.export_name is not None
        ]


class ServerlessConcernStack(Stack):
    """Base of the five serverless concern stacks. It creates no resource by itself.

    - The stack id is a parameter, so an adopter keeps the ids it already deployed.
    - The shared tags of TagRulesBuilder are applied to the stack and so to every resource in it.
    - The stack declares no CloudFormation export: export_value raises and an Output with an export name fails synth.
    """

    def __init__(self, scope: Construct, stack_id: str, *, tenant: TenantBase, **kwargs):
        if "env" not in kwargs and (tenant.AWS_ACCOUNT or tenant.AWS_REGION):
            kwargs["env"] = Environment(account=tenant.AWS_ACCOUNT, region=tenant.AWS_REGION)
        super().__init__(scope, stack_id, **kwargs)
        self.tenant = tenant
        TagRulesBuilder._build_tag_rules(self, tenant)
        self.node.add_validation(_NoExportsValidation(self))

    def export_value(self, *args, **kwargs):
        raise ValueError(
            "A stack of the serverless layout declares no CloudFormation export: an export blocks changing or "
            "deleting the exporting resource. Publish the value with SsmArnPublisher and read it by name."
        )
