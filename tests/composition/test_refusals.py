"""Requirements: An undeclared architecture is refused, and a combination the model refuses never builds anything."""
from dataclasses import replace

import pytest
from aws_cdk import App

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, KeySource, RouteGroup
from cdk_auto_platform.models.stacks.serverless_architecture import ServerlessArchitecture
from cdk_auto_platform.stacks.serverless.platform_builder import ServerlessPlatformBuilder
from cdk_auto_platform.stacks.serverless.platform_settings import AuthWiring
from tests.composition.support import (
    DECISION,
    IDENTITY_SOURCE,
    POOL_ID,
    api_options,
    authorizer_function,
    build,
    group_named,
    public_group,
    spec_for,
    tenant,
    wiring,
)


def _nothing_was_built(app: App) -> bool:
    return list(app.node.children) == []


# Scenario: No architecture
def test_a_blueprint_without_an_architecture_raises_and_names_the_argument():
    app = App()
    with pytest.raises(ValueError, match="architecture"):
        ServerlessPlatformBuilder.build(app, tenant(None), api=api_options(spec_for("cognito")), auth=wiring(spec_for("cognito")))
    assert _nothing_was_built(app)


def test_a_serverless_tenant_with_no_blueprint_raises_and_names_the_argument():
    from tests.composition.test_existing_tenant import _legacy_tenant

    legacy = _legacy_tenant()
    legacy._serverless_blueprint = None
    with pytest.raises(ValueError, match="architecture"):
        ServerlessPlatformBuilder.build(App(), legacy, api=api_options(spec_for("cognito")), auth=wiring(spec_for("cognito")))


# Scenario: Invalid combination
@pytest.mark.parametrize(
    "build_group, rule",
    [
        (lambda: RouteGroup(name="m", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.USAGE_PLAN,), key_source=KeySource.HEADER), "A4"),
        (lambda: RouteGroup(name="m", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.COGNITO,), user_pool=""), "A3"),
        (lambda: RouteGroup(name="m", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.COGNITO, AuthMechanism.USAGE_PLAN), user_pool=POOL_ID), "A5"),
        (
            lambda: RouteGroup(
                name="m",
                routes=("ANY /orders/*",),
                mechanisms=(AuthMechanism.COGNITO, AuthMechanism.USAGE_PLAN),
                user_pool=POOL_ID,
                key_source=KeySource.AUTHORIZER,
            ),
            "A5",
        ),
        (lambda: RouteGroup(name="m", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,)), "A6"),
        (lambda: RouteGroup(name="m", routes=("ANY /orders/*",)), "A1"),
    ],
)
def test_a_combination_the_model_refuses_never_reaches_a_declaration(build_group, rule):
    with pytest.raises(ValueError, match=rule):
        spec = AuthSpec(groups=(build_group(),))
        ServerlessArchitecture(style="synchronous", auth=spec)


def test_an_architecture_whose_auth_was_swapped_for_something_else_is_refused_by_the_builder():
    bad = tenant("synchronous")
    object.__setattr__(bad.serverless_blueprint.architecture, "auth", ["not", "a", "spec"])
    app = App()
    with pytest.raises(ValueError, match="AuthSpec"):
        ServerlessPlatformBuilder.build(app, bad, api=api_options(spec_for("cognito")), auth=wiring(spec_for("cognito")))
    assert _nothing_was_built(app)


def test_a_spec_with_no_authenticator_to_build_is_refused_before_any_resource():
    app = App()
    spec = AuthSpec(groups=(public_group(),))
    with pytest.raises(ValueError, match="authenticat"):
        build(app, "synchronous", spec)
    assert _nothing_was_built(app)


def test_two_authentication_planes_on_one_api_are_refused_in_this_version():
    app = App()
    other = replace(group_named("custom-authorizer"), name="machines", routes=("ANY /partners/*",))
    with pytest.raises(ValueError, match="one authenticator"):
        build(app, "synchronous", spec_for("cognito", other))
    assert _nothing_was_built(app)


def test_custom_authorizer_groups_with_different_decisions_are_refused():
    app = App()
    other = replace(group_named("custom-authorizer"), name="machines", routes=("ANY /partners/*",))
    other = replace(other, authorizer=replace(DECISION, cache_ttl_seconds=60))
    with pytest.raises(ValueError, match="same authorizer decision"):
        build(app, "synchronous", AuthSpec(groups=(group_named("custom-authorizer"), other)))
    assert _nothing_was_built(app)


# What the wiring must carry for the chosen authentication: missing pieces raise, never skip the authorizer
@pytest.mark.parametrize(
    "auth, wiring_args, argument",
    [
        ("cognito", {}, "cognito_identity_source"),
        ("cognito", {"cognito_identity_source": IDENTITY_SOURCE}, "cognito_cache_ttl_seconds"),
        ("custom-authorizer", {}, "authorizer_function"),
        ("custom-authorizer+usage-plan-authorizer", {"authorizer_function": authorizer_function}, "tiers"),
    ],
)
def test_missing_wiring_for_the_declared_mechanism_raises_naming_the_argument(auth, wiring_args, argument):
    app = App()
    with pytest.raises(ValueError, match=argument):
        build(app, "synchronous", spec_for(auth), auth=AuthWiring(**wiring_args))
    assert _nothing_was_built(app)


@pytest.mark.parametrize(
    "auth, extra, argument",
    [
        ("cognito", {"authorizer_function": authorizer_function}, "authorizer_function"),
        ("custom-authorizer", {"tiers": ()} | {"cognito_identity_source": IDENTITY_SOURCE}, "cognito_identity_source"),
        ("custom-authorizer", {"cognito_cache_ttl_seconds": 0}, "cognito_cache_ttl_seconds"),
    ],
)
def test_wiring_for_a_mechanism_that_is_not_declared_is_refused_instead_of_ignored(auth, extra, argument):
    app = App()
    base = wiring(spec_for(auth))
    with pytest.raises(ValueError, match=argument):
        build(app, "synchronous", spec_for(auth), auth=replace(base, **extra))
    assert _nothing_was_built(app)


def test_plan_tiers_without_a_metered_group_are_refused():
    from tests.composition.support import GOLD

    app = App()
    with pytest.raises(ValueError, match="tiers"):
        build(app, "synchronous", spec_for("cognito"), auth=replace(wiring(spec_for("cognito")), tiers=(GOLD,)))
    assert _nothing_was_built(app)


def test_a_failure_while_wiring_removes_the_stacks_it_had_added():
    app = App()
    bad = replace(wiring(spec_for("custom-authorizer")), authorizer_function=lambda stack: None)
    with pytest.raises(ValueError):
        build(app, "event_driven", spec_for("custom-authorizer"), auth=bad)
    assert _nothing_was_built(app)


def test_an_identity_source_the_pug_refuses_leaves_nothing_in_the_app():
    app = App()
    spec = AuthSpec(groups=(replace(group_named("custom-authorizer"), authorizer=replace(DECISION, identity_sources=("Authorization",))),))
    with pytest.raises(ValueError, match="identity source"):
        build(app, "synchronous", spec)
    assert _nothing_was_built(app)


def test_the_api_options_stay_required_so_an_api_is_never_built_with_a_guessed_stage():
    from cdk_auto_platform.stacks.serverless.platform_settings import ApiOptions

    app = App()
    with pytest.raises(ValueError, match="stage_name"):
        build(app, "synchronous", spec_for("cognito"), api=ApiOptions())
    assert _nothing_was_built(app)
