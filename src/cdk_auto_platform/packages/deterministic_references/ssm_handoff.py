import re

from aws_cdk import aws_ssm as ssm
from constructs import Construct

from cdk_auto_platform.packages.deterministic_references.names import SSM_MAX_LENGTH

_PATH = re.compile(r"/[A-Za-z0-9_.\-/]+")


def _check_path(parameter_name: str) -> None:
    if not isinstance(parameter_name, str) or not _PATH.fullmatch(parameter_name):
        raise ValueError(
            f"The parameter name '{parameter_name}' must start with '/' and use only letters, digits and _ . - /. "
            "Build it with ssm_parameter_name."
        )
    if len(parameter_name) > SSM_MAX_LENGTH:
        raise ValueError(f"The parameter name is {len(parameter_name)} characters but the limit is {SSM_MAX_LENGTH}.")


class SsmArnPublisher(ssm.StringParameter):
    """Writes a value (a Lambda ARN) to a deterministic SSM parameter. No CloudFormation export is created.

    Deploy the publishing stack first and order it with add_dependency. Deleting the publisher breaks every reader.
    """

    def __init__(self, scope: Construct, construct_id: str, *, parameter_name: str, value: str):
        _check_path(parameter_name)
        super().__init__(
            scope,
            construct_id,
            parameter_name=parameter_name,
            string_value=value,
            description="Published reference, read by another stack by name.",
        )


class SsmArnReader(Construct):
    """Reads the value back at deploy. A reader deployed before the publisher fails with the parameter name."""

    def __init__(self, scope: Construct, construct_id: str, *, parameter_name: str):
        _check_path(parameter_name)
        super().__init__(scope, construct_id)
        self.parameter_name = parameter_name
        self.value: str = ssm.StringParameter.value_for_string_parameter(self, parameter_name)
