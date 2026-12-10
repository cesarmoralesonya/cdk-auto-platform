"""Requirement: Existing tenants are unchanged. A serverless tenant without an architecture synthesises as before.

The snapshot was written from the code of release 2.2.0, before the composition change existed. The task text says 1.2.0;
the released baseline at the time of this change is 2.2.0, so that is the one pinned.
"""
from enum import Enum

from aws_cdk import App
from aws_cdk.assertions import Template

from cdk_auto_platform.models.blueprints.serverless_blueprint import ServerlessBlueprint
from cdk_auto_platform.models.tenants.infrastructure_types import InfrastructureTypes
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.packages.dynamodb_tables.dynamo_table import DynamoTable
from cdk_auto_platform.packages.dynamodb_tables.table_spec import TableSpec
from cdk_auto_platform.stacks.serverless.persistence_stack.component import PersistenceStack
from cdk_auto_platform.stacks.serverless.serverless_stacks import ServerlessStacks
from tests.helpers import assert_matches_snapshot

SPEC = TableSpec(name_parts=("acme", "orders"), partition_key="pk", sort_key="sk")


class Product(Enum):
    SHOP = "shop"


class OrdersPersistence(PersistenceStack):
    def __init__(self, scope, stack_id, *, tenant, **kwargs):
        super().__init__(scope, stack_id, tenant=tenant, **kwargs)
        DynamoTable(self, "Orders", spec=SPEC, environment=tenant.environment)


def _legacy_tenant() -> TenantBase:
    return TenantBase(
        company="acme",
        product=Product.SHOP,
        principal_dns="example.com",
        infrastructure_type=InfrastructureTypes.SERVERLESS,
        aws_account="111111111111",
        aws_region="eu-west-1",
        serverless_blueprint=ServerlessBlueprint("single", [SPEC]),
    ).dev()


def test_a_tenant_without_an_architecture_synthesises_as_in_2_2_0():
    app = App()
    ServerlessStacks.build(
        app, _legacy_tenant(), ["persistence", "compute", "api", "observability"], stack_types={"persistence": OrdersPersistence}
    )
    templates = {stack.stack_name: Template.from_stack(stack).to_json() for stack in app.node.children if hasattr(stack, "stack_name")}
    assert_matches_snapshot(templates, "serverless_tenant_without_architecture")
