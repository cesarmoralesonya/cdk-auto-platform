from aws_cdk.assertions import Template

from cdk_auto_platform.packages.ecs_cluster.infrastructure import EcsCluster
from tests.helpers import assert_matches_snapshot


def test_ecs_cluster_smoke(stack, vpc, tenant):
    EcsCluster(stack, tenant, vpc)
    template = Template.from_stack(stack)

    template.has_resource_properties(
        "AWS::ECS::Cluster",
        {
            "ClusterName": "acme-demo-dev-ecs-cluster",
            "ClusterSettings": [{"Name": "containerInsights", "Value": "enabled"}],
        },
    )
    # Only the construct's own resource is pinned, so a CDK upgrade that touches the VPC fixture cannot move it.
    assert_matches_snapshot(template.find_resources("AWS::ECS::Cluster"), "ecs_cluster")
