from aws_cdk import RemovalPolicy
from aws_cdk import aws_dynamodb as dynamodb
from constructs import Construct

from cdk_auto_platform.models.environments.app_environment import AppEnvironment
from cdk_auto_platform.packages.dynamodb_tables.table_spec import TableSpec

MAX_GSIS = 20
_DESTROYABLE = (AppEnvironment.LOCAL, AppEnvironment.DEV)
_PROJECTION = {
    "ALL": dynamodb.ProjectionType.ALL,
    "KEYS_ONLY": dynamodb.ProjectionType.KEYS_ONLY,
    "INCLUDE": dynamodb.ProjectionType.INCLUDE,
}


def _attr(name: str) -> dynamodb.Attribute:
    return dynamodb.Attribute(name=name, type=dynamodb.AttributeType.STRING)


class DynamoTable(dynamodb.Table):
    """A dynamodb.Table with the house defaults. A subclass, not a wrapper, so logical IDs do not move."""

    def __init__(self, scope: Construct, construct_id: str, *, spec: TableSpec, environment: AppEnvironment):
        if len(spec.gsis) > MAX_GSIS:
            raise ValueError(
                f"Table '{spec.table_name}' declares {len(spec.gsis)} GSIs but DynamoDB allows {MAX_GSIS} per "
                f"table (the default account quota, raised only through AWS Support). Split the table, "
                f"or drop indexes you no longer query, or ask AWS Support to raise the quota first."
            )
        destroyable = environment in _DESTROYABLE
        super().__init__(
            scope,
            construct_id,
            table_name=spec.table_name,
            partition_key=_attr(spec.partition_key),
            sort_key=_attr(spec.sort_key) if spec.sort_key else None,
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery=None if destroyable else True,
            removal_policy=RemovalPolicy.DESTROY if destroyable else RemovalPolicy.RETAIN,
            time_to_live_attribute=spec.ttl_attribute,
        )
        for gsi in spec.gsis:
            self.add_global_secondary_index(
                index_name=gsi.name,
                partition_key=_attr(gsi.partition_key),
                sort_key=_attr(gsi.sort_key) if gsi.sort_key else None,
                projection_type=_PROJECTION[gsi.projection],
                non_key_attributes=list(gsi.non_key_attributes) or None,
            )
        if spec.logical_id:
            self.node.default_child.override_logical_id(spec.logical_id)
