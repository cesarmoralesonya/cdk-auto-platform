import pytest
from aws_cdk import App, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk.assertions import Template
from constructs import Construct

from cdk_auto_platform.models.environments.app_environment import AppEnvironment
from cdk_auto_platform.packages.dynamodb_tables.dynamo_table import DynamoTable
from cdk_auto_platform.packages.dynamodb_tables.table_spec import GsiSpec, TableSchemaLike, TableSpec
from cdk_auto_platform.packages.dynamodb_tables.tables import (
    MultiTable,
    SingleTable,
    build_manifest,
    check_against_manifest,
    merge_specs,
)

E = AppEnvironment


def new_stack() -> Stack:
    return Stack(App(), "S")


def spec(name="users", gsis=(), **kw) -> TableSpec:
    return TableSpec(name_parts=("acme", name), partition_key="pk", sort_key="sk", gsis=tuple(gsis), **kw)


def gsi(name, pk="g_pk", sk=None, projection="ALL", extra=()):
    return GsiSpec(name, pk, sk, projection, tuple(extra))


# 1.1 defaults per environment
@pytest.mark.parametrize("env", [E.LOCAL, E.DEV])
def test_lower_environments_are_destroyable_without_pitr(env):
    stack = new_stack()
    DynamoTable(stack, "T", spec=spec(), environment=env)
    t = Template.from_stack(stack)
    t.has_resource("AWS::DynamoDB::Table", {"DeletionPolicy": "Delete"})
    assert "PointInTimeRecoverySpecification" not in _props(stack)


@pytest.mark.parametrize("env", [E.UAT, E.PROD])
def test_upper_environments_retain_with_pitr(env):
    stack = new_stack()
    DynamoTable(stack, "T", spec=spec(ttl_attribute="expires"), environment=env)
    t = Template.from_stack(stack)
    t.has_resource(
        "AWS::DynamoDB::Table",
        {
            "DeletionPolicy": "Retain",
            "UpdateReplacePolicy": "Retain",
            "Properties": {
                "BillingMode": "PAY_PER_REQUEST",
                "TableName": "acme-users",
                "PointInTimeRecoverySpecification": {"PointInTimeRecoveryEnabled": True},
                "TimeToLiveSpecification": {"AttributeName": "expires", "Enabled": True},
            },
        },
    )


def test_gsi_projections():
    stack = new_stack()
    gsis = [gsi("GSI1"), gsi("GSI7", "x", "y", "KEYS_ONLY"), gsi("GSI8", projection="INCLUDE", extra=["a"])]
    DynamoTable(stack, "T", spec=spec(gsis=gsis), environment=E.DEV)
    got = {g["IndexName"]: g["Projection"] for g in _props(stack)["GlobalSecondaryIndexes"]}
    assert got == {
        "GSI1": {"ProjectionType": "ALL"},
        "GSI7": {"ProjectionType": "KEYS_ONLY"},
        "GSI8": {"ProjectionType": "INCLUDE", "NonKeyAttributes": ["a"]},
    }


def test_include_projection_needs_attributes_and_only_then():
    with pytest.raises(ValueError, match="INCLUDE"):
        gsi("G", projection="INCLUDE")
    with pytest.raises(ValueError, match="INCLUDE"):
        gsi("G", extra=["a"])
    with pytest.raises(ValueError, match="projection"):
        gsi("G", projection="NOPE")


def _props(stack):
    return next(iter(Template.from_stack(stack).find_resources("AWS::DynamoDB::Table").values()))["Properties"]


# 1.2 logical ids
def test_logical_id_equals_plain_table_under_same_scope_and_id():
    def build(make):
        stack = Stack(App(), "DatabaseStack")
        scope = Construct(stack, "tables")
        make(scope)
        return list(Template.from_stack(stack).find_resources("AWS::DynamoDB::Table"))

    plain = build(
        lambda s: dynamodb.Table(
            s, "UsersTable", partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING)
        )
    )
    ours = build(lambda s: DynamoTable(s, "UsersTable", spec=spec(), environment=E.PROD))
    assert plain == ours


def test_no_wrapper_construct_and_is_a_dynamodb_table():
    stack = new_stack()
    t = DynamoTable(stack, "T", spec=spec(), environment=E.DEV)
    assert isinstance(t, dynamodb.Table)
    assert t.node.scope is stack


def test_pinned_logical_id():
    stack = new_stack()
    DynamoTable(stack, "T", spec=spec(logical_id="PinnedUsers"), environment=E.DEV)
    assert list(Template.from_stack(stack).find_resources("AWS::DynamoDB::Table")) == ["PinnedUsers"]


# explicit specs, irregular names
def test_multitable_uses_declared_names_and_construct_ids():
    stack = new_stack()
    tables = MultiTable(
        stack,
        [spec("people"), spec("mice", construct_id="MiceTable")],
        environment=E.DEV,
    )
    assert set(tables) == {"acme-people", "acme-mice"}
    assert tables["acme-mice"].node.id == "MiceTable"
    names = {r["Properties"]["TableName"] for r in Template.from_stack(stack).find_resources("AWS::DynamoDB::Table").values()}
    assert names == {"acme-people", "acme-mice"}


def test_multitable_rejects_duplicates():
    with pytest.raises(ValueError, match="Duplicate table names"):
        MultiTable(new_stack(), [spec("a"), spec("a")], environment=E.DEV)
    with pytest.raises(ValueError, match="Duplicate construct ids"):
        MultiTable(new_stack(), [spec("a", construct_id="X"), spec("b", construct_id="X")], environment=E.DEV)


def test_empty_name_parts_rejected():
    with pytest.raises(ValueError, match="name_parts"):
        TableSpec(name_parts=("acme", ""), partition_key="pk")


# 1.3 index limits
def test_more_than_20_gsis():
    gsis = [gsi(f"GSI{i}") for i in range(21)]
    with pytest.raises(ValueError) as e:
        DynamoTable(new_stack(), "T", spec=spec(gsis=gsis), environment=E.DEV)
    msg = str(e.value)
    assert "acme-users" in msg and "21" in msg and "20" in msg and "AWS Support" in msg


def test_exactly_20_gsis_is_allowed():
    DynamoTable(new_stack(), "T", spec=spec(gsis=[gsi(f"GSI{i}") for i in range(20)]), environment=E.DEV)


def test_two_indexes_added_at_once():
    base = {"mode": "multi", "tables": {"acme-users": {"gsis": ["A", "B"]}}}
    with pytest.raises(ValueError) as e:
        check_against_manifest([spec(gsis=[gsi(n) for n in "ABCD"])], base, "multi")
    msg = str(e.value)
    assert "'C', 'D'" in msg and "one GSI per stack update" in msg and "one per deploy" in msg


def test_one_added_or_one_removed_is_fine_but_a_swap_is_not():
    base = {"mode": "multi", "tables": {"acme-users": {"gsis": ["A", "B"]}}}
    check_against_manifest([spec(gsis=[gsi(n) for n in "ABC"])], base, "multi")
    check_against_manifest([spec(gsis=[gsi("A")])], base, "multi")
    with pytest.raises(ValueError):
        check_against_manifest([spec(gsis=[gsi(n) for n in "AC"])], base, "multi")


def test_new_table_may_have_many_indexes_on_first_creation():
    base = {"mode": "multi", "tables": {}}
    check_against_manifest([spec(gsis=[gsi(n) for n in "ABC"])], base, "multi")


def test_slot_conflict_in_single_table():
    a = spec("a", gsis=[gsi("GSI7", projection="KEYS_ONLY")])
    b = spec("b", gsis=[gsi("GSI7")])
    with pytest.raises(ValueError) as e:
        SingleTable(new_stack(), "T", ("acme", "all"), [a, b], environment=E.DEV)
    assert "acme-a" in str(e.value) and "acme-b" in str(e.value) and "GSI7" in str(e.value)


def test_single_table_unions_identical_slots():
    a = spec("a", gsis=[gsi("GSI1"), gsi("GSI2")])
    b = spec("b", gsis=[gsi("GSI1"), gsi("GSI3")])
    stack = new_stack()
    SingleTable(stack, "T", ("acme", "all"), [a, b], environment=E.DEV)
    assert sorted(g["IndexName"] for g in _props(stack)["GlobalSecondaryIndexes"]) == ["GSI1", "GSI2", "GSI3"]


def test_single_table_rejects_different_keys_and_ttls():
    a = spec("a")
    b = TableSpec(name_parts=("acme", "b"), partition_key="id")
    with pytest.raises(ValueError, match="primary key"):
        merge_specs(("acme", "all"), [a, b])
    with pytest.raises(ValueError, match="TTL"):
        merge_specs(("acme", "all"), [spec("a", ttl_attribute="x"), spec("b", ttl_attribute="y")])
    with pytest.raises(ValueError, match="at least one"):
        merge_specs(("acme", "all"), [])


# 1.4 mode lock
def test_first_deploy_without_manifest_passes():
    check_against_manifest([spec()], None, "multi")
    check_against_manifest([spec()], None, "single")


def test_mode_switch_refused():
    base = build_manifest("multi", [spec()])
    with pytest.raises(ValueError) as e:
        check_against_manifest([spec()], base, "single")
    assert "data migration" in str(e.value) and "does not perform" in str(e.value)


def test_specs_and_branch_manifest_edited_together_still_caught_against_base():
    base = build_manifest("multi", [spec(gsis=[gsi("A")])])
    edited = [spec(gsis=[gsi("A"), gsi("B"), gsi("C")])]
    branch_manifest = build_manifest("multi", edited)
    check_against_manifest(edited, branch_manifest, "multi")  # the trap: always passes
    with pytest.raises(ValueError, match="'B', 'C'"):
        check_against_manifest(edited, base, "multi")


def test_invalid_mode():
    with pytest.raises(ValueError, match="mode"):
        build_manifest("both", [])
    with pytest.raises(ValueError, match="mode"):
        check_against_manifest([], None, "both")


# 1.5 the schema contract is structural
class FakeTableSchema:
    """Shaped like ltzvf_cross_platform.persistence.schema.TableSchema."""

    def get_partition_key(self):
        return "pk"

    def get_sort_key(self):
        return "sk"

    def get_all_gsis(self):
        return [gsi("GSI1"), {"name": "GSI7", "partition_key": "k", "projection": "KEYS_ONLY"}]


def test_schema_contract():
    schema = FakeTableSchema()
    assert isinstance(schema, TableSchemaLike)
    s = TableSpec.from_schema(("acme", "users"), schema)
    stack = new_stack()
    DynamoTable(stack, "T", spec=s, environment=E.DEV)
    props = _props(stack)
    assert [k["AttributeName"] for k in props["KeySchema"]] == ["pk", "sk"]
    assert {g["IndexName"] for g in props["GlobalSecondaryIndexes"]} == {"GSI1", "GSI7"}
