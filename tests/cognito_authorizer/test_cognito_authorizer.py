import pathlib

import pytest
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Annotations, Match, Template

import cdk_auto_platform.modules.cognito_authorizer as pug_pkg
from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, CustomAuthorizerSpec, KeySource, RouteGroup, Throttle
from cdk_auto_platform.modules.cognito_authorizer import CognitoAuthorizerParams, CognitoAuthorizerPug
from cdk_auto_platform.packages.rest_api import RestApiPackage, RouteAuthorization
from tests.models.auth.test_no_product_strings import find_product_strings

REPO = pathlib.Path(__file__).resolve().parents[2]
POOL_ID = "eu-west-1_AbCdEf123"
SOURCE = "method.request.header.Authorization"


def spec_for(pool) -> AuthSpec:
    return AuthSpec(
        groups=(
            RouteGroup(name="people", routes=("ANY /orders/*", "ANY /billing/*"), mechanisms=(AuthMechanism.COGNITO,), user_pool=pool),
            RouteGroup(name="open", routes=("GET /catalog/*",), public=True),
        )
    )


def params(pool=POOL_ID, **overrides) -> CognitoAuthorizerParams:
    values = {"auth_spec": spec_for(pool), "user_pool": pool, "identity_source": SOURCE, "cache_ttl_seconds": 300}
    values.update(overrides)
    return CognitoAuthorizerParams(**values)


@pytest.fixture
def fn(stack) -> lambda_.Function:
    return lambda_.Function(
        stack, "Handler", runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler", code=lambda_.Code.from_inline("def handler(e, c): return 1")
    )


def build_api(stack, pug, **kwargs):
    return RestApiPackage(
        stack,
        "Rest",
        stage_name="prod",
        stage_throttle=Throttle(rate_limit=100, burst_limit=200),
        authorization=pug,
        allow_origin="https://app.example.com",
        **kwargs,
    )


def resources(stack, kind):
    return Template.from_stack(stack).find_resources(kind)


# Requirement: A missing pool raises
@pytest.mark.parametrize("missing", [None, ""])
def test_no_pool_raises_names_the_argument_and_shows_the_call(missing):
    with pytest.raises(ValueError) as err:
        CognitoAuthorizerParams(auth_spec=spec_for(POOL_ID), user_pool=missing, identity_source=SOURCE, cache_ttl_seconds=0)
    message = str(err.value)
    assert "user_pool" in message
    assert "CognitoAuthorizerParams(" in message


def test_omitting_the_pool_argument_raises_the_same_error():
    with pytest.raises(ValueError, match="user_pool"):
        CognitoAuthorizerParams(auth_spec=spec_for(POOL_ID), identity_source=SOURCE, cache_ttl_seconds=0)


@pytest.mark.parametrize("bad", ["   ", " eu-west-1_AbCdEf123", "eu-west-1_AbCdEf123\n", 12, object()])
def test_an_empty_blank_padded_or_foreign_pool_raises(bad):
    with pytest.raises(ValueError, match="user_pool"):
        params(user_pool=bad)


def test_a_failed_build_leaves_no_api_and_no_authorizer_in_the_template(stack):
    with pytest.raises(ValueError):
        build_api(stack, CognitoAuthorizerPug(stack, params(user_pool="")))
    assert resources(stack, "AWS::ApiGateway::RestApi") == {}
    assert resources(stack, "AWS::ApiGateway::Authorizer") == {}


def test_a_pool_id_synthesises_a_cognito_authorizer_bound_to_that_pool(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params()))
    api.enrol_feature("orders", commands=fn, queries=fn)
    (authorizer,) = resources(stack, "AWS::ApiGateway::Authorizer").values()
    props = authorizer["Properties"]
    assert props["Type"] == "COGNITO_USER_POOLS"
    assert props["IdentitySource"] == SOURCE
    assert props["AuthorizerResultTtlInSeconds"] == 300
    arn = props["ProviderARNs"][0]
    assert POOL_ID in str(arn)


def test_a_pool_construct_synthesises_a_cognito_authorizer_bound_to_it(stack, fn):
    pool = cognito.UserPool(stack, "Pool")
    api = build_api(stack, CognitoAuthorizerPug(stack, params(pool)))
    api.enrol_feature("orders", commands=fn)
    template = Template.from_stack(stack)
    template.has_resource_properties(
        "AWS::ApiGateway::Authorizer", {"Type": "COGNITO_USER_POOLS", "ProviderARNs": [{"Fn::GetAtt": [Match.string_like_regexp("Pool.*"), "Arn"]}]}
    )


def test_the_pug_is_a_route_authorization_strategy_and_plays_the_authorizer(stack):
    pug = CognitoAuthorizerPug(stack, params())
    assert isinstance(pug, RouteAuthorization)
    assert pug.play() is pug.authorizer
    assert isinstance(pug.authorizer, apigw.CognitoUserPoolsAuthorizer)


def test_the_pug_refuses_something_that_is_not_its_params(stack):
    with pytest.raises(ValueError, match="CognitoAuthorizerParams"):
        CognitoAuthorizerPug(stack, {"user_pool": POOL_ID})


def test_a_spec_with_no_cognito_group_is_refused():
    only_public = AuthSpec(groups=(RouteGroup(name="open", routes=("GET /catalog/*",), public=True),))
    with pytest.raises(ValueError, match="cognito"):
        params(auth_spec=only_public)


def test_a_group_of_another_mechanism_is_refused():
    custom = RouteGroup(
        name="machines",
        routes=("ANY /jobs/*",),
        mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,),
        authorizer=CustomAuthorizerSpec(cache_ttl_seconds=0, fail_mode="closed"),
    )
    mixed = AuthSpec(groups=(spec_for(POOL_ID).groups[0], custom))
    with pytest.raises(ValueError, match="machines"):
        params(auth_spec=mixed)


def test_a_metered_group_is_refused_because_this_strategy_does_not_meter():
    metered = RouteGroup(
        name="people", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.COGNITO, AuthMechanism.USAGE_PLAN), user_pool=POOL_ID, key_source=KeySource.HEADER
    )
    with pytest.raises(ValueError, match="people"):
        params(auth_spec=AuthSpec(groups=(metered,)))


def test_a_group_declared_with_a_different_pool_is_refused():
    with pytest.raises(ValueError, match="another user pool"):
        params(auth_spec=spec_for("eu-west-1_Other0000"))


def test_a_group_declared_with_a_different_pool_construct_is_refused(stack):
    with pytest.raises(ValueError, match="another user pool"):
        params(cognito.UserPool(stack, "A"), auth_spec=spec_for(cognito.UserPool(stack, "B")))


# Requirement: Every protected method uses the authorizer
def test_every_protected_method_references_the_authorizer_with_type_cognito(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params()))
    api.enrol_feature("orders", commands=fn, queries=fn)
    api.enrol_feature("billing", commands=fn)
    found = resources(stack, "AWS::ApiGateway::Method")
    assert len(found) == 3
    for method in found.values():
        assert method["Properties"]["AuthorizationType"] == "COGNITO_USER_POOLS"
        assert "AuthorizerId" in method["Properties"]


def test_a_public_method_has_no_authorizer_and_the_protected_one_next_to_it_keeps_it(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params()), public_queries=["catalog"])
    api.enrol_feature("catalog", queries=fn)
    api.enrol_feature("orders", commands=fn)
    found = resources(stack, "AWS::ApiGateway::Method")
    by_type = {m["Properties"]["AuthorizationType"] for m in found.values()}
    assert by_type == {"NONE", "COGNITO_USER_POOLS"}
    for method in found.values():
        if method["Properties"]["AuthorizationType"] == "NONE":
            assert "AuthorizerId" not in method["Properties"]


def test_a_feature_not_in_the_public_list_stays_protected_even_when_another_is_public(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params()), public_queries=["catalog"])
    api.enrol_feature("catalog", queries=fn)
    api.enrol_feature("orders", queries=fn)
    found = resources(stack, "AWS::ApiGateway::Method")
    orders = [m for m in found.values() if m["Properties"]["AuthorizationType"] == "COGNITO_USER_POOLS"]
    assert len(found) == 2 and len(orders) == 1


def test_method_options_for_a_public_group_carry_no_authorizer(stack):
    pug = CognitoAuthorizerPug(stack, params())
    options = pug.method_options(pug.auth_spec.groups[1])
    assert options.authorizer is None
    assert options.authorization_type == apigw.AuthorizationType.NONE


def test_method_options_refuse_a_group_that_is_not_cognito_and_not_public(stack):
    pug = CognitoAuthorizerPug(stack, params())
    foreign = RouteGroup(
        name="machines",
        routes=("ANY /jobs/*",),
        mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,),
        authorizer=CustomAuthorizerSpec(cache_ttl_seconds=0, fail_mode="closed"),
    )
    with pytest.raises(ValueError, match="machines"):
        pug.method_options(foreign)


def test_the_authorizer_logical_id_is_a_parameter(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params(authorizer_logical_id="KeptAuthorizerId")))
    api.enrol_feature("orders", commands=fn)
    assert list(resources(stack, "AWS::ApiGateway::Authorizer")) == ["KeptAuthorizerId"]


def test_the_logical_id_stays_the_cdk_id_when_no_parameter_is_given(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params()))
    api.enrol_feature("orders", commands=fn)
    (logical,) = resources(stack, "AWS::ApiGateway::Authorizer")
    assert logical.startswith("CognitoAuthorizer")


@pytest.mark.parametrize("bad", ["", "   ", None, 7])
def test_a_missing_or_blank_identity_source_raises(bad):
    with pytest.raises(ValueError, match="identity_source"):
        params(identity_source=bad)


# Requirement: The cache TTL is explicit
def test_a_missing_ttl_raises_and_names_the_argument():
    with pytest.raises(ValueError, match="cache_ttl_seconds"):
        CognitoAuthorizerParams(auth_spec=spec_for(POOL_ID), user_pool=POOL_ID, identity_source=SOURCE)


def test_a_ttl_above_the_maximum_raises_and_quotes_it():
    with pytest.raises(ValueError, match="3600"):
        params(cache_ttl_seconds=4000)


@pytest.mark.parametrize("bad", [-1, True, 1.5, "300"])
def test_a_ttl_that_is_not_an_integer_in_range_raises(bad):
    with pytest.raises(ValueError, match="cache_ttl_seconds"):
        params(cache_ttl_seconds=bad)


@pytest.mark.parametrize("ttl", [0, 1, 3600])
def test_the_bounds_of_the_ttl_are_accepted_and_reach_the_template(stack, fn, ttl):
    api = build_api(stack, CognitoAuthorizerPug(stack, params(cache_ttl_seconds=ttl)))
    api.enrol_feature("orders", commands=fn)
    Template.from_stack(stack).has_resource_properties("AWS::ApiGateway::Authorizer", {"AuthorizerResultTtlInSeconds": ttl})


# Requirement: Notices are annotations
def test_building_prints_nothing(stack, fn, capsys):
    api = build_api(stack, CognitoAuthorizerPug(stack, params()))
    api.enrol_feature("orders", commands=fn)
    Template.from_stack(stack)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_a_cached_allow_is_announced_as_an_annotation_not_a_print(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params(cache_ttl_seconds=600)))
    api.enrol_feature("orders", commands=fn)
    Annotations.from_stack(stack).has_info("*", Match.string_like_regexp("600 seconds"))


def test_no_cache_adds_no_revocation_notice(stack, fn):
    api = build_api(stack, CognitoAuthorizerPug(stack, params(cache_ttl_seconds=0)))
    api.enrol_feature("orders", commands=fn)
    assert Annotations.from_stack(stack).find_info("*", Match.any_value()) == []


# Library rules
def test_the_pug_source_has_no_print_and_no_product_string():
    directory = pathlib.Path(pug_pkg.__file__).parent
    assert find_product_strings(directory) == []
    for path in directory.rglob("*.py"):
        assert "print(" not in path.read_text(encoding="utf-8"), path.name


def test_the_docs_state_the_cost_and_the_unverified_token_lifetimes():
    doc = (REPO / "docs" / "cognito-authorizer.md").read_text(encoding="utf-8")
    for figure in ("$14,850", "1,000,000", "not verified"):
        assert figure in doc
    assert doc.count("https://") >= 2
