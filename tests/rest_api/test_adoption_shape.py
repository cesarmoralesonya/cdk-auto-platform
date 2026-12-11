"""The shape of an adopted REST API whose functions come from another stack, pinned to a measured template.

The literals below were read on 2026-12-11 from the synthesised template of a deployed product API stack (aws-cdk-lib
2.253.0, library 2.7.0): its functions are imported from an SSM parameter value, so their ARN is an unresolved token,
and its request authorizer has no identity source and a cache TTL of 0. The template holds no
``AWS::Lambda::Permission`` at all and one ``AWS::ApiGateway::Authorizer`` with these properties:

    AuthorizerResultTtlInSeconds: 0, IdentitySource: "", Type: REQUEST, Name: <literal>, no AuthorizerCredentials
"""

import pytest
from aws_cdk import App, Environment, Stack
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_ssm as ssm
from aws_cdk import Duration
from aws_cdk.assertions import Template

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, CustomAuthorizerSpec, RouteGroup, Throttle
from cdk_auto_platform.modules.lambda_authorizer.infrastructure import LambdaAuthorizerParams, LambdaAuthorizerPug
from cdk_auto_platform.packages.rest_api import RestApiPackage

DECISION = {"cache_ttl_seconds": 0, "fail_mode": "closed", "identity_sources": ()}
AUTHORIZER_NAME = "measured-authorizer-name"
AUTHORIZER_LOGICAL_ID = "measuredauthorizerid"
THROTTLE = Throttle(rate_limit=5000, burst_limit=8000)


def _stack() -> Stack:
    return Stack(App(), "ApiStack", env=Environment(account="111111111111", region="eu-west-1"))


def _imported(stack: Stack, name: str, *, literal: bool = False, skip_permissions: bool = True) -> lambda_.IFunction:
    """A function the way the product imports it: the ARN is an SSM parameter value, so it is an unresolved token.

    ``literal`` gives a plain ARN of the stack's account instead, the contrast case."""
    if literal:
        arn = f"arn:aws:lambda:eu-west-1:111111111111:function:{name}"
    else:
        arn = ssm.StringParameter.value_for_string_parameter(stack, f"/product/{name}/arn")
    return lambda_.Function.from_function_attributes(stack, f"imported-{name}", function_arn=arn, skip_permissions=skip_permissions)


def _spec() -> AuthSpec:
    return AuthSpec(
        groups=(
            RouteGroup(
                name="people",
                routes=("ANY /orders/*", "ANY /billing/*"),
                mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,),
                authorizer=CustomAuthorizerSpec(**DECISION),
            ),
        )
    )


def _pug(stack: Stack, make=_imported, **overrides) -> LambdaAuthorizerPug:
    params = LambdaAuthorizerParams(function=make(stack, "authorizer"), auth_spec=_spec(), **DECISION, **overrides)
    return LambdaAuthorizerPug(stack, params)


def _api(stack: Stack, mode: str, make=_imported) -> RestApiPackage:
    api = RestApiPackage(
        stack,
        "Rest",
        stage_name="api",
        stage_throttle=THROTTLE,
        authorization=_pug(stack, make, name=AUTHORIZER_NAME, logical_id=AUTHORIZER_LOGICAL_ID),
        allow_origin="https://app.example.com",
        invoke_permissions=mode,
    )
    api.enrol_feature("orders", commands=make(stack, "orders-commands"), queries=make(stack, "orders-queries"))
    api.enrol_feature("billing", commands=make(stack, "billing-commands"))
    return api


def _literal(stack: Stack, name: str) -> lambda_.IFunction:
    return _imported(stack, name, literal=True)


def _unskipped(stack: Stack, name: str) -> lambda_.IFunction:
    return _imported(stack, name, skip_permissions=False)


def _authorizer(stack: Stack) -> dict:
    (resource,) = Template.from_stack(stack).find_resources("AWS::ApiGateway::Authorizer").items()
    return {"logical_id": resource[0], **resource[1]}


# Requirement: A function imported from a token ARN is granted nothing by the API stack
@pytest.mark.parametrize("mode", ["per_route", "per_function"])
def test_functions_imported_from_a_token_arn_get_no_permission_in_either_mode(mode):
    stack = _stack()
    _api(stack, mode)
    Template.from_stack(stack).resource_count_is("AWS::Lambda::Permission", 0)


@pytest.mark.parametrize("mode", ["per_route", "per_function"])
def test_the_authorizer_function_imported_from_a_token_arn_gets_no_permission_either(mode):
    stack = _stack()
    _api(stack, mode)
    permissions = Template.from_stack(stack).find_resources("AWS::Lambda::Permission")
    assert [key for key in permissions if "Authorizer" in key] == []


@pytest.mark.parametrize("mode", ["per_route", "per_function"])
def test_a_token_arn_alone_removes_the_permissions_without_skip_permissions(mode):
    stack = _stack()
    _api(stack, mode, _unskipped)
    Template.from_stack(stack).resource_count_is("AWS::Lambda::Permission", 0)


@pytest.mark.parametrize("mode, count", [("per_route", 7), ("per_function", 4)])
def test_literal_arns_of_the_stack_account_do_get_permissions(mode, count):
    """The contrast: three route functions and the authorizer function, each with a plain ARN of this account.

    per_route: two statements per enrolled route (stage and test invoke), three routes, plus the authorizer's one.
    per_function: one per function (three) plus the authorizer's one."""
    stack = _stack()
    _api(stack, mode, _literal)
    Template.from_stack(stack).resource_count_is("AWS::Lambda::Permission", count)


def test_the_two_modes_render_the_same_template_for_such_functions():
    per_route, per_function = _stack(), _stack()
    _api(per_route, "per_route")
    _api(per_function, "per_function")
    assert Template.from_stack(per_route).to_json() == Template.from_stack(per_function).to_json()


# Requirement: An authorizer with no identity source and a TTL of 0 renders as the product's does
def test_the_authorizer_has_ttl_zero_an_empty_identity_source_and_the_request_type():
    stack = _stack()
    _api(stack, "per_route")
    props = _authorizer(stack)["Properties"]
    assert props["AuthorizerResultTtlInSeconds"] == 0
    assert props["IdentitySource"] == ""
    assert props["Type"] == "REQUEST"
    assert props["Name"] == AUTHORIZER_NAME
    assert "AuthorizerCredentials" not in props


def test_the_authorizer_properties_equal_those_of_a_hand_built_request_authorizer():
    library, reference = _stack(), _stack()
    _api(library, "per_route")
    handler = _imported(reference, "authorizer")
    authorizer = apigw.RequestAuthorizer(
        reference, "Auth", handler=handler, identity_sources=[], results_cache_ttl=Duration.seconds(0), authorizer_name=AUTHORIZER_NAME
    )
    api = apigw.RestApi(reference, "Api", deploy=False)
    api.root.add_method("GET", apigw.MockIntegration(), authorizer=authorizer, authorization_type=apigw.AuthorizationType.CUSTOM)
    built = {k: v for k, v in _authorizer(library)["Properties"].items() if k != "RestApiId"}
    expected = {k: v for k, v in _authorizer(reference)["Properties"].items() if k != "RestApiId"}
    assert built == expected


def test_the_logical_id_override_keeps_the_deployed_authorizer_id():
    stack = _stack()
    _api(stack, "per_route")
    assert _authorizer(stack)["logical_id"] == AUTHORIZER_LOGICAL_ID


def test_the_authorizer_carries_a_fail_mode_record_that_a_hand_built_one_lacks():
    stack = _stack()
    _api(stack, "per_route")
    assert _authorizer(stack)["Metadata"] == {"FailMode": "Fail mode: closed."}


def test_an_authorizer_with_a_cache_and_no_identity_source_is_still_refused():
    with pytest.raises(ValueError, match="identity_sources"):
        CustomAuthorizerSpec(cache_ttl_seconds=300, fail_mode="closed", identity_sources=())
