import pytest

from cdk_auto_platform.models.blueprints.serverless_blueprint import (
    PersistenceMode,
    ServerlessBlueprint,
)
from cdk_auto_platform.models.tenants.infrastructure_types import InfrastructureTypes
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.packages.dynamodb_tables.table_spec import TableSpec
from enum import Enum


class Product(Enum):
    APP = "app"


def tenant(infra=InfrastructureTypes.SERVERLESS, **kw):
    return TenantBase("acme", Product.APP, "acme.io", infra, **kw)


@pytest.mark.parametrize("mode", [None, "", "both", "MULTI", 1])
def test_missing_or_invalid_mode_raises_and_lists_valid_values(mode):
    with pytest.raises(ValueError, match=r"\['single', 'multi'\]"):
        ServerlessBlueprint(mode)


@pytest.mark.parametrize("mode", ["single", PersistenceMode.SINGLE])
def test_valid_modes_are_normalised(mode):
    assert ServerlessBlueprint(mode).persistence_mode is PersistenceMode.SINGLE


def test_tenant_exposes_blueprint_with_tables():
    t = TableSpec(name_parts=("acme", "users"), partition_key="pk")
    bp = ServerlessBlueprint("multi", [t])
    assert tenant(serverless_blueprint=bp).serverless_blueprint.tables == (t,)


def test_serverless_tenant_without_blueprint_stays_valid():
    t = tenant()
    with pytest.raises(ValueError, match="not defined"):
        t.serverless_blueprint


def test_blueprint_on_non_serverless_tenant_raises():
    with pytest.raises(ValueError, match="only valid for the serverless"):
        tenant(InfrastructureTypes.RDS_ONLY, serverless_blueprint=ServerlessBlueprint("single"))


def test_wrong_blueprint_type_raises():
    with pytest.raises(ValueError, match="must be a ServerlessBlueprint"):
        tenant(serverless_blueprint="multi")  # type: ignore[arg-type]


def test_mode_omitted_raises_value_error_listing_valid_values():
    with pytest.raises(ValueError, match=r"\['single', 'multi'\]"):
        ServerlessBlueprint()


@pytest.mark.parametrize("tables", ["ab", [1, None]])
def test_tables_must_be_table_specs(tables):
    with pytest.raises(ValueError, match="sequence of TableSpec"):
        ServerlessBlueprint("single", tables)


def test_duplicate_table_names_raise():
    t = TableSpec(name_parts=("acme", "users"), partition_key="pk")
    with pytest.raises(ValueError, match="duplicate table names"):
        ServerlessBlueprint("multi", [t, t])
