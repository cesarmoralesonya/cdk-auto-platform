import json

import pytest
from aws_cdk import App, Environment, Stack
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Match, Template

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, CustomAuthorizerSpec, RouteGroup
from cdk_auto_platform.modules.lambda_authorizer.infrastructure import LambdaAuthorizerParams, LambdaAuthorizerPug
from cdk_auto_platform.packages.rest_api import RestApiPackage
from cdk_auto_platform.packages.rest_api.authorization import RouteAuthorization
from cdk_auto_platform.models.auth import Throttle

HEADER = "method.request.header.Authorization"


def _stack() -> Stack:
    return Stack(App(), "AuthStack", env=Environment(account="111111111111", region="eu-west-1"))


def _fn(stack: Stack, name: str = "") -> lambda_.Function:
    name = name or f"AuthFn{len(stack.node.children)}"
    return lambda_.Function(
        stack,
        name,
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c): return 1"),
    )


def _spec(**kw) -> AuthSpec:
    authorizer = CustomAuthorizerSpec(**{"cache_ttl_seconds": 0, "fail_mode": "closed", **kw})
    return AuthSpec(
        groups=(
            RouteGroup(name="people", routes=tuple(f"ANY /f{i}/*" for i in range(12)), mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,), authorizer=authorizer),
            RouteGroup(name="open", routes=("GET /catalog/*",), public=True),
        )
    )


def _pug(logical_id=None, name=None, **decision) -> LambdaAuthorizerPug:
    stack = _stack()
    params = LambdaAuthorizerParams(function=_fn(stack), auth_spec=_spec(**decision), logical_id=logical_id, name=name, **{"cache_ttl_seconds": 0, "fail_mode": "closed", **decision})
    return LambdaAuthorizerPug(stack, params)


def _refused(match: str, spec=None, **kw) -> None:
    """Building the params with these arguments raises a ValueError that matches."""
    stack = _stack()
    args = {"function": _fn(stack), "auth_spec": spec or _spec(), "cache_ttl_seconds": 0, "fail_mode": "closed", **kw}
    with pytest.raises(ValueError, match=match):
        LambdaAuthorizerParams(**args)


def _props(pug: LambdaAuthorizerPug) -> dict:
    (props,) = [r["Properties"] for r in _authorizer_resources(_api(pug)).values()]
    return props


def _api(pug: LambdaAuthorizerPug, features: int = 1) -> Stack:
    stack = Stack.of(pug.authorizer)
    api = RestApiPackage(
        stack, "Rest", stage_name="prod", stage_throttle=Throttle(rate_limit=10, burst_limit=20),
        authorization=pug, allow_origin="https://app.example.com", public_queries=["catalog"],
    )
    api.enrol_feature("catalog", queries=_fn(stack, "CatalogQuery"))
    for i in range(features):
        api.enrol_feature(f"f{i}", commands=_fn(stack, f"C{i}"), queries=_fn(stack, f"Q{i}"))
    return stack


def _authorizer_resources(stack: Stack) -> dict:
    return Template.from_stack(stack).find_resources("AWS::ApiGateway::Authorizer")


class TestCacheAndIdentitySources:
    def test_empty_sources_with_a_ttl_raises_and_explains_the_cache_key(self):
        with pytest.raises(ValueError, match="cache key"):
            _pug(identity_sources=(), cache_ttl_seconds=300)

    def test_iden_q_shape_has_no_identity_source_and_no_cache(self):
        props = _props(_pug())
        assert props["Type"] == "REQUEST"
        assert props.get("IdentitySource", "") == ""
        assert props["AuthorizerResultTtlInSeconds"] == 0

    def test_header_source_caches_on_that_header(self):
        props = _props(_pug(cache_ttl_seconds=300, identity_sources=(HEADER,)))
        assert props["IdentitySource"] == HEADER
        assert props["AuthorizerResultTtlInSeconds"] == 300

    @pytest.mark.parametrize("ttl", [None, -1, 3601, "300", True, 1.5])
    def test_ttl_is_required_and_bounded(self, ttl):
        _refused("cache_ttl_seconds", cache_ttl_seconds=ttl, fail_mode="closed")

    def test_the_ceiling_is_accepted(self):
        props = _props(_pug(cache_ttl_seconds=3600, identity_sources=(HEADER,)))
        assert props["AuthorizerResultTtlInSeconds"] == 3600

    @pytest.mark.parametrize("source", ["Authorization", "method.request.header.A,method.request.header.B", "", " method.request.header.A", "method.request.header.A\n"])
    def test_identity_source_must_be_one_api_gateway_expression(self, source):
        _refused("identity source", cache_ttl_seconds=300, fail_mode="closed", identity_sources=(source,))

    def test_identity_sources_as_a_bare_string_is_refused(self):
        _refused("identity_sources", cache_ttl_seconds=300, fail_mode="closed", identity_sources=HEADER)


class TestFailMode:
    def test_no_mode_raises(self):
        _refused("fail_mode", fail_mode=None)

    def test_unknown_mode_raises(self):
        _refused("fail_mode", cache_ttl_seconds=0, fail_mode="maybe")

    def test_open_needs_reason_and_bound(self):
        _refused("open_reason", cache_ttl_seconds=0, fail_mode="open", open_bound_seconds=60)
        _refused("open_bound_seconds", fail_mode="open", open_reason="partner outage")

    def test_open_reason_and_bound_appear_in_the_description(self):
        kw = {"fail_mode": "open", "open_reason": "identity provider outage drill", "open_bound_seconds": 900}
        pug = _pug(**kw)
        assert "identity provider outage drill" in pug.description
        assert "900" in pug.description
        (resource,) = _authorizer_resources(_api(pug)).values()
        recorded = json.dumps(resource["Metadata"])
        assert "identity provider outage drill" in recorded
        assert "900" in recorded

    def test_closed_is_recorded_too(self):
        (resource,) = _authorizer_resources(_api(_pug())).values()
        assert "closed" in json.dumps(resource["Metadata"])

    @pytest.mark.parametrize("reason", ["line one\nline two", "x" * 201, "   ", "tab\there"])
    def test_open_reason_must_be_one_short_printable_line(self, reason):
        _refused("open_reason", cache_ttl_seconds=0, fail_mode="open", open_reason=reason, open_bound_seconds=60)

    def test_closed_refuses_a_reason(self):
        _refused("closed", cache_ttl_seconds=0, fail_mode="closed", open_reason="why")


def _authorizer_permissions(stack: Stack) -> list:
    """The invoke permissions of the authorizer function, as their properties."""
    found = Template.from_stack(stack).find_resources("AWS::Lambda::Permission").values()
    return [r["Properties"] for r in found if "AuthFn" in json.dumps(r["Properties"]["FunctionName"])]


def _custom_methods(stack: Stack) -> list:
    found = Template.from_stack(stack).find_resources("AWS::ApiGateway::Method").values()
    return [m for m in found if m["Properties"]["AuthorizationType"] == "CUSTOM"]


class TestInvokePermission:
    def test_one_permission_for_an_api_with_twenty_protected_methods(self):
        stack = _api(_pug(), features=10)
        assert len(_custom_methods(stack)) == 20
        assert len(_authorizer_permissions(stack)) == 1

    def test_the_permission_source_is_the_authorizer_and_no_wildcard(self):
        (perm,) = _authorizer_permissions(_api(_pug()))
        source = json.dumps(perm["SourceArn"])
        assert perm["Principal"] == "apigateway.amazonaws.com"
        assert "/authorizers/" in source
        assert "/*" not in source

    def test_methods_use_the_custom_authorizer(self):
        stack = _api(_pug(), features=2)
        Template.from_stack(stack).has_resource_properties(
            "AWS::ApiGateway::Method", Match.object_like({"AuthorizationType": "CUSTOM", "AuthorizerId": Match.any_value()})
        )


class TestAuthorizerId:
    def test_logical_id_comes_from_the_parameter(self):
        pug = _pug(logical_id="AuthorizerAdopted01")
        assert list(_authorizer_resources(_api(pug))) == ["AuthorizerAdopted01"]

    def test_default_id_is_generated_when_not_given(self):
        (logical_id,) = _authorizer_resources(_api(_pug()))
        assert logical_id.startswith("Authorizer")

    def test_name_comes_from_the_parameter(self):
        props = _props(_pug(name="iden-q-request-authorizer"))
        assert props["Name"] == "iden-q-request-authorizer"

    @pytest.mark.parametrize("bad", ["", " ", "x" * 129, "line\nbreak", 7])
    def test_a_malformed_name_is_refused(self, bad):
        _refused("name", cache_ttl_seconds=0, fail_mode="closed", name=bad)

    @pytest.mark.parametrize("bad", ["", "has space", "a-b", "x" * 256, 5])
    def test_a_malformed_logical_id_is_refused(self, bad):
        _refused("logical_id", cache_ttl_seconds=0, fail_mode="closed", logical_id=bad)


class TestStrategyContract:
    def test_it_implements_route_authorization(self):
        pug = _pug()
        assert isinstance(pug, RouteAuthorization)
        assert pug.authorizer is pug.play()

    def test_protected_group_gets_the_custom_authorizer(self):
        pug = _pug()
        options = pug.method_options(pug.auth_spec.groups[0])
        assert options.authorization_type == apigw.AuthorizationType.CUSTOM
        assert options.authorizer is pug.authorizer

    def test_public_and_foreign_groups_are_refused(self):
        pug = _pug()
        with pytest.raises(ValueError, match="public"):
            pug.method_options(pug.auth_spec.groups[1])
        stranger = RouteGroup(name="people", routes=("ANY /other/*",), mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,), authorizer=CustomAuthorizerSpec(cache_ttl_seconds=0, fail_mode="closed"))
        with pytest.raises(ValueError, match="not part of"):
            pug.method_options(stranger)

    def test_a_group_with_another_authorizer_decision_is_refused(self):
        _refused("differs", cache_ttl_seconds=0, fail_mode="open", open_reason="r", open_bound_seconds=5)

    def test_a_spec_with_a_cognito_group_is_refused(self):
        spec = AuthSpec(groups=(RouteGroup(name="people", routes=("ANY /a/*",), mechanisms=(AuthMechanism.COGNITO,), user_pool="pool-1"),))
        _refused("cognito", spec=spec)

    def test_a_spec_with_no_custom_authorizer_group_is_refused(self):
        _refused("no route group", spec=AuthSpec(groups=(RouteGroup(name="open", routes=("GET /a",), public=True),)))

    def test_a_metered_group_is_refused_until_usage_plans_exist(self):
        from cdk_auto_platform.models.auth import KeySource

        group = RouteGroup(
            name="partners", routes=("ANY /p/*",), mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER, AuthMechanism.USAGE_PLAN), key_source=KeySource.HEADER,
            authorizer=CustomAuthorizerSpec(cache_ttl_seconds=0, fail_mode="closed"),
        )
        _refused("usage-plan", spec=AuthSpec(groups=(group,)))

    def test_function_is_required(self):
        _refused("function", function=None)

    def test_no_parameter_can_carry_a_secret(self):
        import inspect

        names = set(inspect.signature(LambdaAuthorizerParams.__init__).parameters)
        assert not {n for n in names if any(w in n for w in ("secret", "key", "token", "password"))}
