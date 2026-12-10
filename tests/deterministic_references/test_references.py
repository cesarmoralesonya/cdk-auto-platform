import fnmatch
import json
import pathlib

import pytest
from aws_cdk import App, Aws, Environment, Stack
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Template

from cdk_auto_platform.packages.deterministic_references.grants import (
    grant_authorizer_invoke_account_scoped,
    grant_invoke_account_scoped,
)
from cdk_auto_platform.packages.deterministic_references.names import deterministic_name, ssm_parameter_name
from cdk_auto_platform.packages.deterministic_references.ssm_handoff import SsmArnPublisher, SsmArnReader

ENV = Environment(account="111111111111", region="eu-west-1")
PACKAGE = pathlib.Path(__file__).resolve().parents[2] / "src/cdk_auto_platform/packages/deterministic_references"


def _function(stack, name="Fn"):
    return lambda_.Function(
        stack, name, runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c): return 1"),
    )


# Requirement: names are deterministic and checked
def test_name_is_stable():
    a = deterministic_name(("acme", "demo", "dev"), "fn", "orders", "create")
    b = deterministic_name(("acme", "demo", "dev"), "fn", "orders", "create")
    assert a == b == "acme-demo-dev-fn-orders-create"


def test_tenant_may_be_a_single_string():
    assert deterministic_name("acme", "fn", "x") == "acme-fn-x"


def test_prefix_is_a_parameter_so_existing_names_are_kept():
    assert deterministic_name("acme", "fn", "x", prefix="legacy") == "legacy-acme-fn-x"


def test_too_long_raises_with_limit_and_length():
    with pytest.raises(ValueError) as err:
        deterministic_name("acme", "fn", "x" * 80, max_length=64)
    assert "64" in str(err.value) and str(len("acme-fn-" + "x" * 80)) in str(err.value)


def test_limit_is_a_parameter():
    assert deterministic_name("acme", "fn", "x" * 80, max_length=200).endswith("x" * 80)


def test_refused_character_raises():
    with pytest.raises(ValueError, match="character"):
        deterministic_name("acme", "fn", "bad name!")


def test_empty_part_raises():
    with pytest.raises(ValueError, match="empty"):
        deterministic_name("acme", "fn", "")
    with pytest.raises(ValueError, match="empty"):
        deterministic_name((), "fn", "x")


def test_ssm_parameter_name_is_a_path():
    assert ssm_parameter_name(("acme", "dev"), "fn-arn", "orders") == "/acme/dev/fn-arn/orders"


def test_ssm_parameter_name_rejects_slash_in_part():
    with pytest.raises(ValueError, match="character"):
        ssm_parameter_name("acme", "fn-arn", "a/b")


# Requirement: the SSM hand off creates no export
def test_hand_off_creates_no_export():
    app = App()
    pub_stack = Stack(app, "Pub", env=ENV)
    read_stack = Stack(app, "Read", env=ENV)
    fn = _function(pub_stack)
    name = ssm_parameter_name("acme", "fn-arn", "orders")
    SsmArnPublisher(pub_stack, "Publish", parameter_name=name, value=fn.function_arn)
    reader = SsmArnReader(read_stack, "Read", parameter_name=name)
    assert reader.value
    for stack in (pub_stack, read_stack):
        template = Template.from_stack(stack).to_json()
        assert not any("Export" in out for out in template.get("Outputs", {}).values())
    pub = Template.from_stack(pub_stack)
    pub.has_resource_properties("AWS::SSM::Parameter", {"Name": name, "Type": "String"})
    assert "ssm" in json.dumps(Template.from_stack(read_stack).to_json()).lower()


def test_both_stacks_together_snapshot_shape():
    app = App()
    pub_stack = Stack(app, "Pub", env=ENV)
    read_stack = Stack(app, "Read", env=ENV)
    name = ssm_parameter_name("acme", "fn-arn", "orders")
    SsmArnPublisher(pub_stack, "Publish", parameter_name=name, value=_function(pub_stack).function_arn)
    SsmArnReader(read_stack, "Reader", parameter_name=name)
    read_stack.add_dependency(pub_stack)
    params = {
        k: v for k, v in Template.from_stack(read_stack).to_json()["Parameters"].items() if k != "BootstrapVersion"
    }
    assert [p["Default"] for p in params.values()] == [name]
    assert [p["Type"] for p in params.values()] == ["AWS::SSM::Parameter::Value<String>"]
    assert "Outputs" not in Template.from_stack(read_stack).to_json()


@pytest.mark.parametrize("bad", ["no-slash", "/has space", "/" + "a" * 1100, ""])
def test_publisher_rejects_bad_parameter_name(bad):
    stack = Stack(App(), "S", env=ENV)
    with pytest.raises(ValueError):
        SsmArnPublisher(stack, "P", parameter_name=bad, value="x")


def test_reader_rejects_bad_parameter_name():
    stack = Stack(App(), "S", env=ENV)
    with pytest.raises(ValueError):
        SsmArnReader(stack, "R", parameter_name="no-slash")


# Requirement: the invoke grant is scoped
def test_invoke_grant_is_scoped_to_account_and_region():
    stack = Stack(App(), "S", env=ENV)
    grant_invoke_account_scoped(_function(stack))
    perm = Template.from_stack(stack).find_resources("AWS::Lambda::Permission")
    props = next(iter(perm.values()))["Properties"]
    assert props["Principal"] == "apigateway.amazonaws.com"
    source = json.dumps(props["SourceArn"])
    assert "eu-west-1" in source and "111111111111" in source
    assert ":*:*" not in source.replace("execute-api:eu-west-1:111111111111", "")
    assert "execute-api:*:" not in source and ":*:execute" not in source


def test_invoke_grant_requires_a_concrete_environment():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="account and region"):
        grant_invoke_account_scoped(_function(stack))


def test_invoke_grant_twice_with_same_id_is_distinct_by_id():
    stack = Stack(App(), "S", env=ENV)
    fn = _function(stack)
    grant_invoke_account_scoped(fn)
    grant_invoke_account_scoped(fn, permission_id="Other")
    assert len(Template.from_stack(stack).find_resources("AWS::Lambda::Permission")) == 2


# Requirement: the authorizer invoke grant matches the authorizer source ARN
# Documented AWS formats: authorizer arn:aws:execute-api:region:account:api-id/authorizers/authorizer-id,
# integration arn:aws:execute-api:region:account:api-id/stage/method/path. Real acceptance by API Gateway is not
# verified here (no AWS account); these tests assert the template against the documented formats.
AUTHORIZER_ARN = "arn:aws:execute-api:eu-west-1:111111111111:a1b2c3d4e5/authorizers/xyz789"
INTEGRATION_ARN = "arn:aws:execute-api:eu-west-1:111111111111:a1b2c3d4e5/prod/GET/orders"


def _permission_props(stack):
    perms = Template.from_stack(stack).find_resources("AWS::Lambda::Permission")
    return [(k, _resolved(v["Properties"])) for k, v in perms.items()]


def _flatten(source):
    """Render the partition token as the commercial partition; a plain string passes through."""
    parts = source["Fn::Join"][1]
    return "".join(x if isinstance(x, str) else "aws" for x in parts)


def _resolved(props):
    return {**props, "SourceArn": _flatten(props["SourceArn"])}


def _authorizer_pattern():
    stack = Stack(App(), "S", env=ENV)
    grant_authorizer_invoke_account_scoped(_function(stack))
    (_, props), = _permission_props(stack)
    return props


def test_authorizer_grant_matches_documented_authorizer_arn():
    props = _authorizer_pattern()
    assert isinstance(props["SourceArn"], str)
    assert fnmatch.fnmatchcase(AUTHORIZER_ARN, props["SourceArn"])


def test_authorizer_grant_does_not_match_an_integration_arn():
    assert not fnmatch.fnmatchcase(INTEGRATION_ARN, _authorizer_pattern()["SourceArn"])


def test_integration_grant_does_not_match_authorizer_arn_which_is_why_the_sibling_exists():
    stack = Stack(App(), "S", env=ENV)
    grant_invoke_account_scoped(_function(stack))
    (_, props), = _permission_props(stack)
    assert fnmatch.fnmatchcase(INTEGRATION_ARN, props["SourceArn"])
    assert not fnmatch.fnmatchcase(AUTHORIZER_ARN, props["SourceArn"])


def test_authorizer_grant_is_scoped_to_account_and_region():
    props = _authorizer_pattern()
    assert props["SourceArn"] == "arn:aws:execute-api:eu-west-1:111111111111:*/authorizers/*"
    assert props["SourceAccount"] == "111111111111"
    assert props["Principal"] == "apigateway.amazonaws.com"
    assert props["Action"] == "lambda:InvokeFunction"


def test_authorizer_grant_other_account_or_region_does_not_match():
    pattern = _authorizer_pattern()["SourceArn"]
    assert not fnmatch.fnmatchcase(AUTHORIZER_ARN.replace("111111111111", "222222222222"), pattern)
    assert not fnmatch.fnmatchcase(AUTHORIZER_ARN.replace("eu-west-1", "us-east-1"), pattern)


# Requirement: the integration grant is unchanged
def test_integration_grant_output_is_unchanged():
    stack = Stack(App(), "S", env=ENV)
    fn = _function(stack)
    grant_invoke_account_scoped(fn)
    (key, props), = _permission_props(stack)
    assert key.startswith("FnApiGatewayInvoke")
    assert props == {
        "Action": "lambda:InvokeFunction",
        "FunctionName": {"Fn::GetAtt": [stack.get_logical_id(fn.node.default_child), "Arn"]},
        "Principal": "apigateway.amazonaws.com",
        "SourceAccount": "111111111111",
        "SourceArn": "arn:aws:execute-api:eu-west-1:111111111111:*/*/*/*",
    }


# Requirement: both grants coexist on one function
def test_both_grants_coexist_on_one_function():
    stack = Stack(App(), "S", env=ENV)
    fn = _function(stack)
    grant_invoke_account_scoped(fn)
    grant_authorizer_invoke_account_scoped(fn)
    keys = [k for k, _ in _permission_props(stack)]
    assert len(keys) == 2
    assert len({k for k in keys}) == 2


# Requirement: the authorizer grant fails closed
def test_authorizer_grant_requires_a_concrete_environment():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="account and region"):
        grant_authorizer_invoke_account_scoped(_function(stack))


PARTIAL_ENVIRONMENTS = {
    "only account": Environment(account="111111111111"),
    "only region": Environment(region="eu-west-1"),
    "account token": Environment(account=Aws.ACCOUNT_ID, region="eu-west-1"),
}


@pytest.mark.parametrize("grant", [grant_invoke_account_scoped, grant_authorizer_invoke_account_scoped])
@pytest.mark.parametrize("env", PARTIAL_ENVIRONMENTS.values(), ids=PARTIAL_ENVIRONMENTS.keys())
def test_partial_environment_fails_closed_for_both_grants(grant, env):
    stack = Stack(App(), "S", env=env)
    with pytest.raises(ValueError, match="account and region"):
        grant(_function(stack))


def test_authorizer_grant_custom_permission_id():
    stack = Stack(App(), "S", env=ENV)
    grant_authorizer_invoke_account_scoped(_function(stack), permission_id="AuthInvoke")
    (key, _), = _permission_props(stack)
    assert key.startswith("FnAuthInvoke")


# Guard: the package carries no product string
def test_package_carries_no_product_string():
    banned = ("iden-q", "iden_q", "idenq", "xtellaris", "ltzvf", "marketplace")
    for path in PACKAGE.rglob("*.py"):
        text = path.read_text().lower()
        for word in banned:
            assert word not in text, f"{path.name} contains the product string '{word}'"


@pytest.mark.parametrize("bad", [" ", "/", "", "--", None, "*"])
def test_a_separator_the_service_refuses_raises(bad):
    with pytest.raises(ValueError, match="separator"):
        deterministic_name("acme", "fn", "x", separator=bad)


def test_parts_containing_the_separator_can_collide_and_the_docstring_says_so():
    assert deterministic_name(("a-b", "c"), "fn") == deterministic_name(("a", "b-c"), "fn")
    assert "can build one name from different inputs" in deterministic_name.__doc__
