"""Synthesise stacks shaped like the two consumers (3.1, 3.2).

The iden-q inventory of pinned logical IDs is not available to this repository, so the logical IDs are compared
with a plain dynamodb.Table created under the same scope and construct id, which is what the consumer has today.
"""

from aws_cdk import App, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk.assertions import Template
from constructs import Construct

from cdk_auto_platform.models.environments.app_environment import AppEnvironment
from cdk_auto_platform.packages.dynamodb_tables.table_spec import GsiSpec, TableSpec
from cdk_auto_platform.packages.dynamodb_tables.tables import (
    MultiTable,
    SingleTable,
    build_manifest,
    check_against_manifest,
    merge_specs,
)

GSI_COUNTS = [7, 4, 3, 2, 2, 2, 2, 1, 0, 0, 0, 0, 0, 0]  # 14 tables, 23 GSIs, 6 without
TTL_TABLES = {0, 3, 8}


def _gsis(n):
    out = []
    for i in range(1, n + 1):
        out.append(GsiSpec(f"GSI{i}", f"g{i}pk", f"g{i}sk", "KEYS_ONLY" if i == 7 else "ALL"))
    return tuple(out)


def iden_q_specs():
    return [
        TableSpec(
            name_parts=("acme", "iden", f"feature{i}"),
            partition_key="pk",
            sort_key="sk",
            gsis=_gsis(n),
            ttl_attribute="ttl" if i in TTL_TABLES else None,
            construct_id=f"Feature{i}Table",
        )
        for i, n in enumerate(GSI_COUNTS)
    ]


def _db_stack():
    stack = Stack(App(), "DatabaseStack")
    return stack, Construct(stack, "Tables")


def test_iden_q_shape_multi():
    specs = iden_q_specs()
    stack, scope = _db_stack()
    MultiTable(scope, specs, environment=AppEnvironment.PROD)
    template = Template.from_stack(stack)
    tables = template.find_resources("AWS::DynamoDB::Table")
    assert len(tables) == 14
    assert sum(len(t["Properties"].get("GlobalSecondaryIndexes", [])) for t in tables.values()) == 23

    ref_stack, ref_scope = _db_stack()
    for s in specs:
        dynamodb.Table(
            ref_scope,
            s.construct_id,
            partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
        )
    assert set(tables) == set(Template.from_stack(ref_stack).find_resources("AWS::DynamoDB::Table"))


def test_iden_q_shape_single_has_seven_slots_and_gsi7_keys_only():
    stack, scope = _db_stack()
    SingleTable(scope, "Table", ("acme", "iden"), iden_q_specs(), environment=AppEnvironment.PROD)
    (table,) = Template.from_stack(stack).find_resources("AWS::DynamoDB::Table").values()
    gsis = {g["IndexName"]: g["Projection"]["ProjectionType"] for g in table["Properties"]["GlobalSecondaryIndexes"]}
    assert sorted(gsis) == [f"GSI{i}" for i in range(1, 8)]
    assert gsis["GSI7"] == "KEYS_ONLY" and all(v == "ALL" for k, v in gsis.items() if k != "GSI7")


def test_xtellaris_shape_single_six_gsis():
    spec = TableSpec(("acme", "xt"), "pk", "sk", _gsis(6))
    stack, scope = _db_stack()
    SingleTable(scope, "Table", ("acme", "xt"), [spec], environment=AppEnvironment.PROD)
    (table,) = Template.from_stack(stack).find_resources("AWS::DynamoDB::Table").values()
    assert len(table["Properties"]["GlobalSecondaryIndexes"]) == 6


def test_manifest_round_trip_passes_for_the_deployed_shape():
    specs = iden_q_specs()
    manifest = build_manifest("multi", specs)
    check_against_manifest(specs, manifest, "multi")
    single = [merge_specs(("acme", "iden"), specs)]
    check_against_manifest(single, build_manifest("single", single), "single")
