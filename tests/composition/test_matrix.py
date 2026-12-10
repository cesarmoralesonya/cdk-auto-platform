"""Requirement: Style and authentication are independent. The six cells of the matrix and the model's other valid cells."""
import pytest
from aws_cdk import App
from aws_cdk.assertions import Template

from cdk_auto_platform.models.auth import all_valid_combinations
from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from tests.composition.support import (
    DECISION,
    MATRIX_AUTH,
    POOL_ID,
    STYLES,
    build,
    build_cell,
    public_group,
    spec_for,
    synth_all,
)

PROTECTED = [g.name for g in all_valid_combinations(POOL_ID, DECISION) if not g.public]


def _methods(cell):
    return cell.template(ServerlessConcern.API).find_resources("AWS::ApiGateway::Method").values()


def _exports(template: Template) -> list:
    return [o for o in template.to_json().get("Outputs", {}).values() if "Export" in o]


def test_the_matrix_has_the_six_cells_of_the_architecture_fit():
    assert len(STYLES) * len(MATRIX_AUTH) == 6
    assert set(MATRIX_AUTH) <= {g.name for g in all_valid_combinations(POOL_ID, DECISION)}


# Scenario: Matrix
@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("auth", MATRIX_AUTH)
def test_each_of_the_six_cells_synthesises(style, auth):
    cell = build_cell(style, auth)
    assert len(synth_all(cell)) == len(cell.platform.stacks)


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("auth", MATRIX_AUTH)
def test_each_cell_passes_the_auth_aspect_with_no_open_method(style, auth):
    methods = list(_methods(build_cell(style, auth)))
    assert methods
    protected = [m for m in methods if m["Properties"]["HttpMethod"] != "OPTIONS"]
    assert protected and all(m["Properties"]["AuthorizationType"] != "NONE" for m in protected)


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("auth", PROTECTED)
def test_every_valid_authentication_of_the_model_builds_under_both_styles(style, auth):
    cell = build_cell(style, auth)
    metered = "usage-plan" in auth
    for method in _methods(cell):
        props = method["Properties"]
        assert props["AuthorizationType"] != "NONE"
        assert props.get("ApiKeyRequired", False) is metered or props["HttpMethod"] == "OPTIONS"
    assert bool(cell.template(ServerlessConcern.API).find_resources("AWS::ApiGateway::UsagePlan")) is metered


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize(
    "auth, authorization_type",
    [("cognito", "COGNITO_USER_POOLS"), ("custom-authorizer", "CUSTOM"), ("custom-authorizer+usage-plan-authorizer", "CUSTOM")],
)
def test_the_chosen_mechanism_is_the_one_on_the_methods(style, auth, authorization_type):
    types = {m["Properties"]["AuthorizationType"] for m in _methods(build_cell(style, auth)) if m["Properties"]["HttpMethod"] != "OPTIONS"}
    assert types == {authorization_type}


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("auth", MATRIX_AUTH)
def test_no_cell_declares_a_cloudformation_export(style, auth):
    assert [e for t in synth_all(build_cell(style, auth)) for e in _exports(t)] == []


@pytest.mark.parametrize("style", STYLES)
def test_a_public_group_beside_a_protected_one_builds_and_stays_open_only_where_declared(style):
    cell = build_cell(style, "custom-authorizer", public_group())
    cell.platform.api.enrol_feature("catalog", queries=cell.platform.api.api.root.node.scope and _catalog_function(cell))
    types = {
        (m["Properties"]["HttpMethod"], m["Properties"]["AuthorizationType"]) for m in _methods(cell) if m["Properties"]["HttpMethod"] != "OPTIONS"
    }
    assert ("GET", "NONE") in types and ("POST", "CUSTOM") in types


def _catalog_function(cell):
    from aws_cdk import aws_lambda as lambda_

    return lambda_.Function(
        cell.platform.stacks[ServerlessConcern.API],
        "CatalogQueries",
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c): return 1"),
    )


def test_the_same_declaration_changes_only_the_messaging_concern_between_the_styles():
    sync, event = build_cell("synchronous", "cognito"), build_cell("event_driven", "cognito")
    assert set(event.platform.stacks) - set(sync.platform.stacks) == {ServerlessConcern.MESSAGING}
    for concern in sync.platform.stacks:
        assert sync.template(concern).to_json().get("Resources", {}).keys() == event.template(concern).to_json().get("Resources", {}).keys()


def test_building_twice_gives_equal_templates():
    first, second = build_cell("event_driven", "custom-authorizer+usage-plan-authorizer"), build_cell("event_driven", "custom-authorizer+usage-plan-authorizer")
    for concern in first.platform.stacks:
        assert first.template(concern).to_json() == second.template(concern).to_json()


def test_a_cell_is_built_from_the_declaration_alone():
    app = App()
    platform = build(app, "synchronous", spec_for("cognito"))
    assert platform.architecture.auth.groups[0].name == "cognito"


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("auth", MATRIX_AUTH)
def test_the_auth_aspect_is_live_on_every_cell_an_open_method_added_later_fails_synth(style, auth):
    cell = build_cell(style, auth)
    cell.platform.api.api.root.add_resource("leak").add_method("GET")
    with pytest.raises(Exception, match="no authorization and is not in the public list"):
        cell.template(ServerlessConcern.API)


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("auth", MATRIX_AUTH)
def test_the_builder_adds_no_grant_of_its_own_to_the_api_stack(style, auth):
    template = build_cell(style, auth).template(ServerlessConcern.API)
    assert template.find_resources("AWS::IAM::Policy") == {}
    # the only role is the one of the authorizer function the consumer's factory built; Cognito has none
    assert len(template.find_resources("AWS::IAM::Role")) == (0 if auth == "cognito" else 1)
    permissions = template.find_resources("AWS::Lambda::Permission")
    assert len(permissions) == (0 if auth == "cognito" else 1)
