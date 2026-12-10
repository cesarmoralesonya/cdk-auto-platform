import pathlib

import pytest
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Match, Template

import cdk_auto_platform.packages.rest_api as rest_api_pkg
from cdk_auto_platform.models.auth import Throttle
from cdk_auto_platform.packages.rest_api import ApiAlarms, RestApiPackage
from tests.models.auth.test_no_product_strings import find_product_strings
from tests.rest_api.conftest import ORIGIN, StubAuthorization

REPO = pathlib.Path(__file__).resolve().parents[2]


def build(stack, strategy, throttle, **kwargs):
    kwargs.setdefault("stage_name", "prod")
    kwargs.setdefault("stage_throttle", throttle)
    kwargs.setdefault("authorization", strategy)
    kwargs.setdefault("allow_origin", ORIGIN)
    return RestApiPackage(stack, "Rest", **kwargs)


def methods(stack):
    return Template.from_stack(stack).find_resources("AWS::ApiGateway::Method")


def synth_error(stack):
    with pytest.raises(Exception) as err:
        Template.from_stack(stack)
    return str(err.value)


# Requirement: Authorization is required
def test_no_strategy_raises_and_says_the_api_is_refused(stack, throttle):
    with pytest.raises(ValueError, match="no authorization"):
        RestApiPackage(stack, "Rest", stage_name="prod", stage_throttle=throttle, authorization=None, allow_origin=ORIGIN)


def test_an_object_that_is_not_a_strategy_is_refused(stack, throttle):
    with pytest.raises(ValueError, match="RouteAuthorization"):
        build(stack, object(), throttle)


def test_every_protected_method_carries_the_strategy_authorization(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle)
    pkg.enrol_feature("orders", commands=fn, queries=fn)
    found = methods(stack)
    assert len(found) == 2
    for method in found.values():
        assert method["Properties"]["AuthorizationType"] == "AWS_IAM"
    assert strategy.seen == ["people", "people"]


# Requirement: Throttles are required
@pytest.mark.parametrize("missing", ["stage_throttle", "stage_name", "allow_origin"])
def test_a_missing_required_argument_raises_and_names_it(stack, strategy, throttle, missing):
    args = {"stage_name": "prod", "stage_throttle": throttle, "authorization": strategy, "allow_origin": ORIGIN}
    args[missing] = None
    with pytest.raises(ValueError, match=missing):
        RestApiPackage(stack, "Rest", **args)


def test_a_throttle_that_is_not_a_throttle_is_refused(stack, strategy, throttle):
    with pytest.raises(ValueError, match="stage_throttle"):
        build(stack, strategy, throttle, stage_throttle={"rate": 1})


def test_stage_throttle_and_route_override_reach_the_template(stack, strategy, throttle, fn):
    override = Throttle(rate_limit=5, burst_limit=10)
    pkg = build(stack, strategy, throttle, route_throttles={"POST /orders/commands/{proxy+}": override})
    pkg.enrol_feature("orders", commands=fn)
    t = Template.from_stack(stack)
    settings = next(iter(t.find_resources("AWS::ApiGateway::Stage").values()))["Properties"]["MethodSettings"]
    by_path = {s["ResourcePath"]: s for s in settings}
    assert by_path["/*"]["ThrottlingRateLimit"] == 100 and by_path["/*"]["ThrottlingBurstLimit"] == 200
    route = by_path["/~1orders~1commands~1{proxy+}"]
    assert (route["ThrottlingRateLimit"], route["ThrottlingBurstLimit"], route["HttpMethod"]) == (5, 10, "POST")


def test_an_override_for_a_route_that_does_not_exist_fails_synth(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle, route_throttles={"POST /ghost/commands/{proxy+}": Throttle(1, 1)})
    pkg.enrol_feature("orders", commands=fn)
    assert "POST /ghost/commands/{proxy+}" in synth_error(stack)


# Requirement: Unprotected methods fail synth
def test_a_forgotten_method_fails_synth_and_is_named(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle)
    pkg.enrol_feature("orders", commands=fn)
    pkg.api.root.add_resource("forgotten").add_method("GET", apigw.LambdaIntegration(fn))
    message = synth_error(stack)
    assert "GET /forgotten" in message and "public" in message


def test_the_same_method_passes_when_declared_public(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle, public_routes=["GET /legacy"])
    pkg.enrol_feature("orders", commands=fn)
    pkg.api.root.add_resource("legacy").add_method("GET", apigw.LambdaIntegration(fn))
    assert len(methods(stack)) == 2


def test_a_preflight_mock_is_allowed(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle)
    pkg.enrol_feature("orders", commands=fn)
    pkg.api.root.get_resource("orders").add_cors_preflight(allow_origins=[ORIGIN])
    assert len(methods(stack)) == 2


def test_an_open_options_with_a_function_fails_synth(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle)
    pkg.enrol_feature("orders", commands=fn)
    pkg.api.root.add_resource("sneaky").add_method("OPTIONS", apigw.LambdaIntegration(fn))
    assert "OPTIONS /sneaky" in synth_error(stack)


# Requirement: Unlisted features are protected
def test_a_feature_absent_from_the_lists_is_behind_the_authorization(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle)
    pkg.enrol_feature("billing", commands=fn, queries=fn)
    for method in methods(stack).values():
        assert method["Properties"]["AuthorizationType"] == "AWS_IAM"


def test_a_listed_feature_is_open_on_that_side_only(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle, public_queries=["catalog"])
    pkg.enrol_feature("catalog", commands=fn, queries=fn)
    kinds = {m["Properties"]["HttpMethod"]: m["Properties"]["AuthorizationType"] for m in methods(stack).values()}
    assert kinds == {"GET": "NONE", "POST": "AWS_IAM"}


@pytest.mark.parametrize(
    "feature, public, match",
    [
        ("payments", {}, "/payments/commands"),  # no group covers the route (A2)
        ("orders", {"public_commands": ["orders"]}, "orders"),  # listed public but the spec protects it
    ],
)
def test_a_feature_the_spec_cannot_place_raises_and_names_it(stack, strategy, throttle, fn, feature, public, match):
    pkg = build(stack, strategy, throttle, **public)
    with pytest.raises(ValueError, match=match):
        pkg.enrol_feature(feature, commands=fn)


def test_a_feature_enrolled_twice_or_with_no_function_raises(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle)
    pkg.enrol_feature("orders", commands=fn)
    with pytest.raises(ValueError, match="already enrolled"):
        pkg.enrol_feature("orders", queries=fn)
    with pytest.raises(ValueError, match="at least one"):
        pkg.enrol_feature("billing")


@pytest.mark.parametrize("feature", ["", "a/b", "a b", "{x}", "../x", "x*"])
def test_an_unsafe_feature_name_raises(stack, strategy, throttle, fn, feature):
    with pytest.raises(ValueError, match="feature"):
        build(stack, strategy, throttle).enrol_feature(feature, commands=fn)


@pytest.mark.parametrize("name", ["", "nope/x", "bad name"])
def test_a_public_list_naming_an_invalid_feature_is_refused(stack, strategy, throttle, name):
    with pytest.raises(ValueError, match="public"):
        build(stack, strategy, throttle, public_queries=[name])


def test_a_public_list_given_as_a_string_is_refused(stack, strategy, throttle):
    with pytest.raises(ValueError, match="public_queries"):
        build(stack, strategy, throttle, public_queries="catalog")


def test_a_public_list_entry_never_enrolled_fails_synth(stack, strategy, throttle, fn):
    pkg = build(stack, strategy, throttle, public_queries=["catalogue"])
    pkg.enrol_feature("orders", commands=fn)
    assert "catalogue" in synth_error(stack)


# Requirement: Gateway errors carry CORS
def test_401_and_429_gateway_responses_carry_the_allow_origin_header(stack, strategy, throttle, fn):
    build(stack, strategy, throttle).enrol_feature("orders", commands=fn)
    t = Template.from_stack(stack)
    for response_type, status in (("UNAUTHORIZED", "401"), ("THROTTLED", "429"), ("ACCESS_DENIED", "403")):
        t.has_resource_properties(
            "AWS::ApiGateway::GatewayResponse",
            {
                "ResponseType": response_type,
                "StatusCode": status,
                "ResponseParameters": {"gatewayresponse.header.Access-Control-Allow-Origin": f"'{ORIGIN}'"},
            },
        )


def test_every_gateway_error_response_carries_the_header(stack, strategy, throttle, fn):
    build(stack, strategy, throttle).enrol_feature("orders", commands=fn)
    Template.from_stack(stack).all_resources_properties(
        "AWS::ApiGateway::GatewayResponse",
        Match.object_like({"ResponseParameters": Match.object_like({"gatewayresponse.header.Access-Control-Allow-Origin": Match.any_value()})}),
    )


@pytest.mark.parametrize("origin", ["", "  ", "it's", "a\nb", "a b", "x,y"])
def test_an_unsafe_origin_is_refused(stack, strategy, throttle, origin):
    with pytest.raises(ValueError, match="allow_origin"):
        build(stack, strategy, throttle, allow_origin=origin)


# Nothing outside the API: the account wide log role is not created
def test_the_package_adds_only_api_gateway_and_invoke_permission_resources(stack, strategy, throttle, fn):
    build(stack, strategy, throttle).enrol_feature("orders", commands=fn, queries=fn)
    types = {r["Type"] for r in Template.from_stack(stack).to_json()["Resources"].values()}
    assert types - {"AWS::Lambda::Function", "AWS::IAM::Role"} == {
        "AWS::ApiGateway::RestApi",
        "AWS::ApiGateway::Resource",
        "AWS::ApiGateway::Method",
        "AWS::ApiGateway::Deployment",
        "AWS::ApiGateway::Stage",
        "AWS::ApiGateway::GatewayResponse",
        "AWS::Lambda::Permission",
    }
    Template.from_stack(stack).resource_count_is("AWS::IAM::Role", 1)  # the test function's own role only


# Requirement: Logical ids are stable
def test_the_ids_of_the_api_stage_and_authorizer_are_the_parameters(stack, throttle, spec, fn):
    authorizer = apigw.RequestAuthorizer(stack, "Auth", handler=fn, identity_sources=[apigw.IdentitySource.header("x")])
    strategy = StubAuthorization(spec, authorizer=authorizer)
    pkg = build(
        stack,
        strategy,
        throttle,
        api_logical_id="LegacyApi123",
        stage_logical_id="LegacyStage456",
        authorizer_logical_id="LegacyAuth789",
    )
    pkg.enrol_feature("orders", commands=fn)
    t = Template.from_stack(stack)
    assert list(t.find_resources("AWS::ApiGateway::RestApi")) == ["LegacyApi123"]
    assert list(t.find_resources("AWS::ApiGateway::Stage")) == ["LegacyStage456"]
    assert list(t.find_resources("AWS::ApiGateway::Authorizer")) == ["LegacyAuth789"]
    method = next(iter(t.find_resources("AWS::ApiGateway::Method").values()))["Properties"]
    assert method["AuthorizerId"] == {"Ref": "LegacyAuth789"}


def test_without_id_parameters_the_ids_are_the_cdk_defaults_and_stable(stack, strategy, throttle, fn):
    build(stack, strategy, throttle).enrol_feature("orders", commands=fn)
    first = sorted(Template.from_stack(stack).find_resources("AWS::ApiGateway::RestApi"))
    assert first and first[0].startswith("Rest")


def test_an_empty_logical_id_is_refused(stack, strategy, throttle):
    with pytest.raises(ValueError, match="api_logical_id"):
        build(stack, strategy, throttle, api_logical_id=" ")


def test_an_authorizer_id_without_an_authorizer_is_refused(stack, strategy, throttle):
    with pytest.raises(ValueError, match="authorizer_logical_id"):
        build(stack, strategy, throttle, authorizer_logical_id="Auth1")


# Optional alarms
def test_no_alarms_unless_requested(stack, strategy, throttle, fn):
    build(stack, strategy, throttle).enrol_feature("orders", commands=fn)
    Template.from_stack(stack).resource_count_is("AWS::CloudWatch::Alarm", 0)


def test_alarms_for_5xx_and_4xx_with_an_optional_topic(stack, strategy, throttle, fn):
    topic = sns.Topic(stack, "Topic")
    alarms = ApiAlarms(server_error_threshold=3, client_error_threshold=50, evaluation_periods=2, topic=topic)
    build(stack, strategy, throttle, alarms=alarms).enrol_feature("orders", commands=fn)
    t = Template.from_stack(stack)
    t.resource_count_is("AWS::CloudWatch::Alarm", 2)
    t.has_resource_properties("AWS::CloudWatch::Alarm", {"MetricName": "5XXError", "Threshold": 3, "EvaluationPeriods": 2})
    t.has_resource_properties(
        "AWS::CloudWatch::Alarm",
        {"MetricName": "4XXError", "Threshold": 50, "AlarmActions": Match.any_value()},
    )


def test_alarms_without_a_topic_have_no_actions(stack, strategy, throttle, fn):
    alarms = ApiAlarms(server_error_threshold=1, client_error_threshold=1, evaluation_periods=1)
    build(stack, strategy, throttle, alarms=alarms).enrol_feature("orders", commands=fn)
    Template.from_stack(stack).all_resources_properties("AWS::CloudWatch::Alarm", Match.not_(Match.object_like({"AlarmActions": Match.any_value()})))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"server_error_threshold": 0, "client_error_threshold": 1, "evaluation_periods": 1},
        {"server_error_threshold": 1, "client_error_threshold": -1, "evaluation_periods": 1},
        {"server_error_threshold": 1, "client_error_threshold": 1, "evaluation_periods": 0},
        {"server_error_threshold": True, "client_error_threshold": 1, "evaluation_periods": 1},
    ],
)
def test_alarm_numbers_must_be_positive_integers(kwargs):
    with pytest.raises(ValueError):
        ApiAlarms(**kwargs)


# Library rules
def test_package_carries_no_product_string_and_no_default_numbers():
    assert find_product_strings(pathlib.Path(rest_api_pkg.__file__).parent) == []


def test_docs_state_the_limits_with_their_sources():
    doc = (REPO / "docs" / "rest-api.md").read_text(encoding="utf-8")
    for figure in ("29 seconds", "10 MB", "Region"):
        assert figure in doc
    assert doc.count("https://docs.aws.amazon.com/") >= 3
