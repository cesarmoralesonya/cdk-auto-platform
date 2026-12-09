from enum import Enum

import pytest
from aws_cdk import App, Environment, Stack
from aws_cdk import aws_ec2 as ec2

from cdk_auto_platform.models.environments.app_environment import AppEnvironment
from cdk_auto_platform.models.tenants.infrastructure_types import InfrastructureTypes
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.models.vpc.ip_ranges_types import IpPrivateRanges
from cdk_auto_platform.models.vpc.prefix_list_cidr import PrefixListCidr




class Product(Enum):
    DEMO = "demo"


@pytest.fixture
def tenant() -> TenantBase:
    return TenantBase(
        company="acme",
        product=Product.DEMO,
        principal_dns="example.com",
        infrastructure_type=InfrastructureTypes.RDS_ONLY,
        aws_account="111111111111",
        aws_region="eu-west-1",
        ip_private_ranges=IpPrivateRanges.SMALL_COMPANY,
        prefix_list_cidrs=[PrefixListCidr("10.0.0.0/24", "office")],
    ).dev()


@pytest.fixture
def stack() -> Stack:
    return Stack(App(), "TestStack", env=Environment(account="111111111111", region="eu-west-1"))


@pytest.fixture
def vpc(stack: Stack) -> ec2.Vpc:
    return ec2.Vpc(stack, "Vpc", max_azs=2)
