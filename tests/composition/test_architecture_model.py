"""The declaration: ServerlessArchitecture and the optional field of the blueprint."""
import pytest

from cdk_auto_platform.models.auth import AuthSpec
from cdk_auto_platform.models.blueprints.serverless_blueprint import ServerlessBlueprint
from cdk_auto_platform.models.stacks.serverless_architecture import ArchitectureStyle, ServerlessArchitecture
from tests.composition.support import spec_for, tenant


@pytest.mark.parametrize("style", ["synchronous", "event_driven", ArchitectureStyle.SYNCHRONOUS, ArchitectureStyle.EVENT_DRIVEN])
def test_a_valid_style_is_normalised_to_the_enum(style):
    assert isinstance(ServerlessArchitecture(style=style, auth=spec_for("cognito")).style, ArchitectureStyle)


@pytest.mark.parametrize("style", [None, "", "async", "SYNCHRONOUS", 1])
def test_a_missing_or_unknown_style_raises_and_lists_the_valid_ones(style):
    with pytest.raises(ValueError, match=r"\['synchronous', 'event_driven'\]"):
        ServerlessArchitecture(style=style, auth=spec_for("cognito"))


@pytest.mark.parametrize("auth", [None, [], "cognito", {"groups": []}, object()])
def test_auth_must_be_an_auth_spec(auth):
    with pytest.raises(ValueError, match="AuthSpec"):
        ServerlessArchitecture(style="synchronous", auth=auth)


def test_the_declaration_is_immutable():
    architecture = ServerlessArchitecture(style="synchronous", auth=spec_for("cognito"))
    with pytest.raises(Exception):
        architecture.style = ArchitectureStyle.EVENT_DRIVEN


def test_the_blueprint_architecture_is_optional_and_defaults_to_none():
    assert ServerlessBlueprint("single").architecture is None


def test_the_blueprint_keeps_the_declaration():
    architecture = ServerlessArchitecture(style="event_driven", auth=spec_for("custom-authorizer"))
    assert ServerlessBlueprint("single", architecture=architecture).architecture is architecture


@pytest.mark.parametrize("architecture", ["event_driven", {"style": "synchronous"}, spec_for("cognito")])
def test_the_blueprint_refuses_something_that_is_not_an_architecture(architecture):
    with pytest.raises(ValueError, match="ServerlessArchitecture"):
        ServerlessBlueprint("single", architecture=architecture)


def test_the_tenant_exposes_the_architecture_through_its_blueprint():
    assert tenant("event_driven").serverless_blueprint.architecture.style is ArchitectureStyle.EVENT_DRIVEN


def test_a_declaration_can_only_be_built_from_a_valid_auth_model():
    # The model refuses a meter alone, so no ServerlessArchitecture can carry one.
    from cdk_auto_platform.models.auth import AuthMechanism, KeySource, RouteGroup

    with pytest.raises(ValueError, match="A4"):
        AuthSpec(groups=(RouteGroup(name="meter", routes=("GET /x",), mechanisms=(AuthMechanism.USAGE_PLAN,), key_source=KeySource.HEADER),))
