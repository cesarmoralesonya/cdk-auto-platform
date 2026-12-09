from types import SimpleNamespace

from aws_cdk import aws_rds as rds
from aws_cdk import aws_route53 as route53
from aws_cdk.assertions import Template
from enum import Enum

from cdk_auto_platform.models.blueprints.database_blueprint import DatabaseBlueprint
from cdk_auto_platform.models.database.engine_types import EngineTypes
from cdk_auto_platform.models.database.instance_family import InstanceFamily
from cdk_auto_platform.models.database.instance_size import InstanceSize
from cdk_auto_platform.models.database.rds_capacity import RdsCapacity
from cdk_auto_platform.models.database.rds_performance import RdsPerformance
from cdk_auto_platform.packages.databases.infrastructure import Databases


class Instances(Enum):
    MAIN = "main"


def test_databases_smoke(stack, vpc, tenant):
    engine = rds.DatabaseInstanceEngine.mysql(version=rds.MysqlEngineVersion.VER_8_0)
    performance = RdsPerformance(engine, InstanceFamily.T3, InstanceSize.MICRO)
    assert performance.engine_type is EngineTypes.MYSQL
    tenant._builder_blueprints(
        rds_blueprints={Instances.MAIN: DatabaseBlueprint(RdsCapacity(), performance)}
    )
    # FederatedDns does a hosted zone lookup that needs AWS credentials, so the test passes the two zones directly.
    dns = SimpleNamespace(
        main_zone=route53.HostedZone.from_hosted_zone_attributes(
            stack, "MainZone", hosted_zone_id="Z0000000000000", zone_name="demo.example.com"
        ),
        private_zone=route53.PrivateHostedZone(
            stack, "PrivateZone", vpc=vpc, zone_name="internal.demo.example.com"
        ),
    )

    Databases(stack, tenant, vpc, [Instances.MAIN], dns)
    template = Template.from_stack(stack)

    template.has_resource_properties(
        "AWS::RDS::DBInstance",
        {"DBInstanceIdentifier": "acme-demo-dev-main-db-server", "StorageType": "gp3", "MultiAZ": False},
    )
