import json

import pytest
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_cognito as cognito
from aws_cdk.assertions import Match, Template

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, CustomAuthorizerSpec, KeySource, RouteGroup
from cdk_auto_platform.packages.usage_plans import MeteredAuthorization, UsagePlans, unmetered_spec
from tests.usage_plans.support import (
    BASIC,
    DECISION,
    GOLD,
    KEY_VALUE_SHAPE,
    abuse_group,
    build,
    cognito_pug,
    function,
    lambda_authorizer,
    leaf_strings,
    metered_group,
    new_stack,
    open_group,
    resources,
)


def _methods(built):
    return resources(built, "AWS::ApiGateway::Method")


def _by_route(built):
    """Method resources keyed by 'HTTP /path' read from the logical resource path they are placed on."""
    template = built.template().to_json()
    out = {}
    for method in _methods(built).values():
        props = method["Properties"]
        out.setdefault(props["HttpMethod"], []).append(props)
    return out, template


def _synth_error(built) -> str:
    with pytest.raises(Exception) as err:
        built.template()
    return str(err.value)


# Requirement: The template holds no keys
class TestNoKeysInTheTemplate:
    def test_no_key_resource_is_synthesised(self):
        built = build()
        assert resources(built, "AWS::ApiGateway::ApiKey") == {}
        assert resources(built, "AWS::ApiGateway::UsagePlanKey") == {}

    def test_no_string_in_the_template_has_the_shape_of_a_key_value(self):
        template = build().template().to_json()
        assert [s for s in leaf_strings(template) if KEY_VALUE_SHAPE.match(s)] == []

    def test_the_scan_is_not_vacuous_it_finds_a_planted_value(self):
        planted = {"Resources": {"X": {"Properties": {"Value": "Abcdefghij0123456789Klmnop"}}}}
        assert [s for s in leaf_strings(planted) if KEY_VALUE_SHAPE.match(s)] == ["Abcdefghij0123456789Klmnop"]

    def test_a_key_with_a_literal_value_added_to_the_stack_fails_synth_and_says_why(self):
        built = build()
        apigw.CfnApiKey(built.stack, "Leaked", value="Abcdefghij0123456789Klmnop", enabled=True)
        message = _synth_error(built)
        assert "key value" in message and "Leaked" in message
        assert "Abcdefghij0123456789Klmnop" not in message

    def test_a_key_attached_to_a_plan_of_this_api_fails_synth(self):
        built = build()
        key = apigw.CfnApiKey(built.stack, "Issued", enabled=True)
        apigw.CfnUsagePlanKey(built.stack, "Attach", key_id=key.ref, key_type="API_KEY", usage_plan_id=built.plans.plans["gold"].usage_plan_id)
        assert "runtime" in _synth_error(built)

    def test_no_construct_parameter_accepts_a_key_value(self):
        import inspect

        for target in (UsagePlans.__init__, MeteredAuthorization.__init__, UsagePlans.grant_manage_keys):
            assert not [p for p in inspect.signature(target).parameters if "key" in p and p != "key_source"], target


# Requirement: A metered group requires a key
class TestMeteredGroupRequiresAKey:
    def test_every_generated_method_of_the_metered_group_requires_the_key(self):
        built = build()
        metered = [m for m in _methods(built).values() if m["Properties"]["AuthorizationType"] == "CUSTOM"]
        assert len(metered) == 2
        assert all(m["Properties"].get("ApiKeyRequired") is True for m in metered)

    def test_an_open_group_that_is_not_metered_asks_for_no_key(self):
        built = build()
        open_methods = [m for m in _methods(built).values() if m["Properties"]["AuthorizationType"] == "NONE"]
        assert open_methods and all("ApiKeyRequired" not in m["Properties"] for m in open_methods)

    def test_a_public_abuse_protection_group_requires_the_key_without_an_authorizer(self):
        built = build(groups=(metered_group(KeySource.HEADER), abuse_group(), open_group()), features=("orders",), public_queries=("catalog", "search"))
        abuse = [m for m in _methods(built).values() if m["Properties"]["AuthorizationType"] == "NONE" and m["Properties"].get("ApiKeyRequired")]
        assert len(abuse) == 1

    def test_a_method_without_a_key_fails_synth_and_names_the_method(self):
        built = build()
        orders = built.api.api.root.get_resource("orders")
        orders.add_resource("export").add_method(
            "GET", apigw.MockIntegration(), authorizer=built.strategy.authorizer, authorization_type=apigw.AuthorizationType.CUSTOM
        )
        message = _synth_error(built)
        assert "GET /orders/export" in message and "API key" in message

    def test_any_method_without_a_key_is_refused_too(self):
        built = build()
        built.api.api.root.get_resource("orders").add_resource("all").add_method(
            "ANY", apigw.MockIntegration(), authorizer=built.strategy.authorizer, authorization_type=apigw.AuthorizationType.CUSTOM
        )
        assert "ANY /orders/all" in _synth_error(built)

    def test_the_preflight_of_a_metered_group_requires_no_key_and_no_authorizer(self):
        built = build()
        built.api.api.root.get_resource("orders").add_resource("cors").add_method(
            "OPTIONS", apigw.MockIntegration(), authorization_type=apigw.AuthorizationType.NONE
        )
        built.template().has_resource_properties(
            "AWS::ApiGateway::Method",
            {"HttpMethod": "OPTIONS", "AuthorizationType": "NONE", "Integration": {"Type": "MOCK"}, "ApiKeyRequired": Match.absent()},
        )

    def test_a_preflight_that_calls_a_function_is_not_an_exception_to_the_rule(self):
        built = build()
        built.api.api.root.get_resource("orders").add_resource("cors").add_method(
            "OPTIONS", apigw.LambdaIntegration(function(built.stack, "Leak")), authorization_type=apigw.AuthorizationType.NONE
        )
        assert "OPTIONS /orders/cors" in _synth_error(built)

    def test_the_preflight_allowance_is_the_named_constant_of_the_model(self):
        from cdk_auto_platform.models.auth import PREFLIGHT_METHOD

        assert PREFLIGHT_METHOD == "OPTIONS"


# Requirement: The authorizer key source needs the authorizer
class TestKeySource:
    @pytest.mark.parametrize("source,expected", [(KeySource.AUTHORIZER, "AUTHORIZER"), (KeySource.HEADER, "HEADER")])
    def test_the_api_carries_the_key_source_of_its_groups(self, source, expected):
        built = build(groups=(metered_group(source), open_group()))
        built.template().has_resource_properties("AWS::ApiGateway::RestApi", {"ApiKeySourceType": expected})
        assert built.plans.key_source is source

    def test_authorizer_on_a_cognito_strategy_raises_at_construction_and_offers_header(self):
        spec = AuthSpec(groups=(metered_group(KeySource.AUTHORIZER), open_group()))
        stack = new_stack()
        cognito_group = RouteGroup(name="partners", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.COGNITO,), user_pool="eu-west-1_Example")
        inner = cognito_pug(stack, AuthSpec(groups=(cognito_group, open_group())))
        with pytest.raises(ValueError, match="HEADER"):
            MeteredAuthorization(inner, spec)

    def test_the_model_already_refuses_the_pairing_on_a_cognito_group(self):
        with pytest.raises(ValueError, match="header"):
            RouteGroup(
                name="p", routes=("ANY /o/*",), mechanisms=(AuthMechanism.COGNITO, AuthMechanism.USAGE_PLAN), user_pool="eu-west-1_Example", key_source=KeySource.AUTHORIZER
            )

    def test_header_on_a_cognito_strategy_is_accepted(self):
        stack = new_stack()
        group = RouteGroup(
            name="partners", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.COGNITO, AuthMechanism.USAGE_PLAN), user_pool="eu-west-1_Example", key_source=KeySource.HEADER
        )
        spec = AuthSpec(groups=(group,))
        strategy = MeteredAuthorization(cognito_pug(stack, spec), spec)
        assert strategy.key_source is KeySource.HEADER

    def test_two_key_sources_on_one_api_are_refused_and_both_groups_are_named(self):
        stack = new_stack()
        spec = AuthSpec(groups=(metered_group(KeySource.AUTHORIZER, "a", ("ANY /a/*",)), metered_group(KeySource.HEADER, "b", ("ANY /b/*",))))
        with pytest.raises(ValueError, match="'a'.*'b'|'b'.*'a'"):
            MeteredAuthorization(lambda_authorizer(stack, spec), spec)

    def test_an_authorizer_that_does_not_belong_to_the_spec_is_refused(self):
        stack = new_stack()
        spec = AuthSpec(groups=(metered_group(), open_group()))
        other = AuthSpec(groups=(metered_group(name="elsewhere", routes=("ANY /x/*",)),))
        with pytest.raises(ValueError, match="same groups"):
            MeteredAuthorization(lambda_authorizer(stack, other), spec)

    def test_a_spec_with_no_metered_group_is_refused(self):
        stack = new_stack()
        spec = AuthSpec(groups=(RouteGroup(name="p", routes=("ANY /o/*",), mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,), authorizer=CustomAuthorizerSpec(**DECISION)),))
        with pytest.raises(ValueError, match="no metered"):
            MeteredAuthorization(lambda_authorizer(stack, spec), spec)

    def test_the_unmetered_spec_keeps_the_authenticator_and_drops_the_meter(self):
        spec = AuthSpec(groups=(metered_group(), abuse_group(), open_group()))
        plain = unmetered_spec(spec)
        assert [g.name for g in plain.groups] == [g.name for g in spec.groups]
        assert not any(g.is_metered or g.key_source or g.abuse_protection for g in plain.groups)
        assert [g.public for g in plain.groups] == [g.public for g in spec.groups]


# Requirement: A plan needs its numbers (the package side)
class TestPackageArguments:
    def test_no_tier_is_refused(self):
        built = build()
        with pytest.raises(ValueError, match="tiers"):
            UsagePlans(built.stack, "Again", api=built.api, tiers=())

    def test_a_tier_that_is_not_a_plan_tier_is_refused(self):
        built = build()
        with pytest.raises(ValueError, match="PlanTier"):
            UsagePlans(built.stack, "Again", api=built.api, tiers=({"name": "x"},))

    def test_two_tiers_with_one_name_are_refused(self):
        with pytest.raises(ValueError, match="gold"):
            build(tiers=(GOLD, GOLD))

    def test_an_api_whose_strategy_does_not_meter_is_refused(self):
        from tests.rest_api.conftest import StubAuthorization, _protected

        stack = new_stack()
        spec = AuthSpec(groups=(_protected("p", "ANY /o/*"),))
        from cdk_auto_platform.models.auth import Throttle
        from cdk_auto_platform.packages.rest_api import RestApiPackage

        api = RestApiPackage(stack, "Rest", stage_name="prod", stage_throttle=Throttle(1, 2), authorization=StubAuthorization(spec), allow_origin="https://a.example.com")
        with pytest.raises(ValueError, match="MeteredAuthorization"):
            UsagePlans(stack, "Plans", api=api, tiers=(GOLD,))

    def test_an_api_in_another_stack_is_refused(self):
        built = build()
        with pytest.raises(ValueError, match="same stack"):
            UsagePlans(new_stack(), "Plans", api=built.api, tiers=(GOLD,))

    def test_one_package_per_api(self):
        built = build()
        with pytest.raises(ValueError, match="already"):
            UsagePlans(built.stack, "Second", api=built.api, tiers=(BASIC,))
