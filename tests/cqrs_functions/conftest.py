import pytest
from aws_cdk import RemovalPolicy
from aws_cdk import aws_dynamodb as dynamodb

from cdk_auto_platform.modules.custom_lambda.infrastructure import LambdaConfig, LambdaPlatform


@pytest.fixture
def code_dir(tmp_path):
    (tmp_path / "handler.py").write_text("def lambda_handler(event, context):\n    return 1\n")
    return str(tmp_path)


@pytest.fixture
def table(stack):
    return dynamodb.Table(
        stack,
        "Orders",
        partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
        removal_policy=RemovalPolicy.DESTROY,
    )


@pytest.fixture
def build_kwargs(code_dir):
    """The required arguments of CqrsFunctions, with neutral values."""
    return dict(
        source_for=lambda site: code_dir,
        platform=LambdaPlatform.CODE,
        command_config=LambdaConfig(memory_size_mb=256, timeout_seconds=10),
        query_config=LambdaConfig(memory_size_mb=128, timeout_seconds=5),
    )

