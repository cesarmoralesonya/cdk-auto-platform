from typing import Sequence

from aws_cdk import ArnFormat, Stack
from aws_cdk import aws_iam as iam
from constructs import Construct

CREATE_KEY = "apigateway:POST"
UPDATE_KEY = "apigateway:PATCH"
ATTACH_KEY = "apigateway:POST"


def _arn(scope: Construct, resource: str, name: str = None) -> str:
    return Stack.of(scope).format_arn(service="apigateway", account="", resource=resource, resource_name=name, arn_format=ArnFormat.SLASH_RESOURCE_NAME)


def manage_keys(scope: Construct, grantee: iam.IGrantable, plan_ids: Sequence[str]) -> iam.Grant:
    """Create a key, update a key, and attach a key to the plans of this API. Nothing else.

    Creating a key cannot be limited to one API (a key belongs to no API until it is attached), so a key is created on the
    key collection. Attaching is limited to the key collections of the plans passed. No delete and no change of a plan.
    """
    create = iam.Grant.add_to_principal(grantee=grantee, actions=[CREATE_KEY], resource_arns=[_arn(scope, "/apikeys")])
    update = iam.Grant.add_to_principal(grantee=grantee, actions=[UPDATE_KEY], resource_arns=[_arn(scope, "/apikeys", "*")])
    attach = iam.Grant.add_to_principal(grantee=grantee, actions=[ATTACH_KEY], resource_arns=[_arn(scope, "/usageplans", f"{plan_id}/keys") for plan_id in plan_ids])
    return create.combine(update).combine(attach)
