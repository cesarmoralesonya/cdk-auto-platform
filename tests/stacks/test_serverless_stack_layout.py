import ast
import pathlib

import pytest
from aws_cdk import App, Aws, CfnOutput, Environment, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Template

from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from cdk_auto_platform.packages.deterministic_references.names import ssm_parameter_name
from cdk_auto_platform.packages.deterministic_references.ssm_handoff import SsmArnPublisher, SsmArnReader
from cdk_auto_platform.stacks.serverless.api_stack.component import ApiStack
from cdk_auto_platform.stacks.serverless.compute_stack.component import ComputeStack
from cdk_auto_platform.stacks.serverless.messaging_stack.component import MessagingStack
from cdk_auto_platform.stacks.serverless.observability_stack.component import ObservabilityStack
from cdk_auto_platform.stacks.serverless.persistence_stack.component import PersistenceStack
from cdk_auto_platform.stacks.serverless.serverless_stacks import ServerlessStacks

SRC = pathlib.Path(__file__).resolve().parents[2] / "src" / "cdk_auto_platform"
ALL = ["persistence", "messaging", "compute", "api", "observability"]


def _names(app):
    return [s.stack_name for s in app.synth().stacks]


# Requirement: One stack per concern
def test_two_concerns_build_exactly_two_stacks(tenant):
    app = App()
    built = ServerlessStacks.build(app, tenant, ["persistence", "compute"])
    assert set(built) == {ServerlessConcern.PERSISTENCE, ServerlessConcern.COMPUTE}
    assert len(app.synth().stacks) == 2


def test_enum_members_are_accepted_too(tenant):
    built = ServerlessStacks.build(App(), tenant, [ServerlessConcern.OBSERVABILITY])
    assert list(built) == [ServerlessConcern.OBSERVABILITY]


def test_unknown_concern_raises_and_lists_the_valid_ones(tenant):
    with pytest.raises(ValueError) as err:
        ServerlessStacks.build(App(), tenant, ["persistence", "storage"])
    for valid in ALL:
        assert valid in str(err.value)
    assert "storage" in str(err.value)


def test_a_bare_string_is_refused_not_iterated_by_character(tenant):
    with pytest.raises(ValueError, match="list"):
        ServerlessStacks.build(App(), tenant, "persistence")


def test_an_empty_request_raises(tenant):
    with pytest.raises(ValueError, match="at least one"):
        ServerlessStacks.build(App(), tenant, [])


def test_a_repeated_concern_builds_one_stack(tenant):
    app = App()
    ServerlessStacks.build(app, tenant, ["persistence", "persistence"])
    assert len(app.synth().stacks) == 1


def test_stack_ids_default_to_a_name_built_from_the_tenant(tenant):
    built = ServerlessStacks.build(App(), tenant, ["persistence"])
    assert built[ServerlessConcern.PERSISTENCE].node.id == "acme-demo-dev-persistence"


def test_stack_id_is_a_parameter_so_an_adopter_keeps_its_ids(tenant):
    built = ServerlessStacks.build(
        App(), tenant, ["persistence", "compute"],
        stack_ids={"persistence": "LegacyDatabase", ServerlessConcern.COMPUTE: "LegacyCompute"},
    )
    assert built[ServerlessConcern.PERSISTENCE].node.id == "LegacyDatabase"
    assert built[ServerlessConcern.COMPUTE].node.id == "LegacyCompute"


def test_stack_id_for_a_concern_not_requested_raises(tenant):
    with pytest.raises(ValueError, match="api"):
        ServerlessStacks.build(App(), tenant, ["persistence"], stack_ids={"api": "X"})


def test_stack_types_let_a_consumer_supply_its_own_subclass(tenant):
    class Mine(PersistenceStack):
        pass

    built = ServerlessStacks.build(App(), tenant, ["persistence"], stack_types={"persistence": Mine})
    assert type(built[ServerlessConcern.PERSISTENCE]) is Mine


def test_stack_type_that_is_not_the_base_class_raises(tenant):
    with pytest.raises(ValueError, match="PersistenceStack"):
        ServerlessStacks.build(App(), tenant, ["persistence"], stack_types={"persistence": Stack})


def test_each_base_class_is_the_class_built(tenant):
    built = ServerlessStacks.build(App(), tenant, ALL)
    assert isinstance(built[ServerlessConcern.PERSISTENCE], PersistenceStack)
    assert isinstance(built[ServerlessConcern.MESSAGING], MessagingStack)
    assert isinstance(built[ServerlessConcern.COMPUTE], ComputeStack)
    assert isinstance(built[ServerlessConcern.API], ApiStack)
    assert isinstance(built[ServerlessConcern.OBSERVABILITY], ObservabilityStack)


def test_base_stacks_create_nothing_by_themselves(tenant):
    app = App()
    ServerlessStacks.build(app, tenant, ALL)
    for stack in app.synth().stacks:
        assert Template.from_json(stack.template).to_json().get("Resources", {}) == {}


def test_stack_takes_account_and_region_from_the_tenant(tenant):
    built = ServerlessStacks.build(App(), tenant, ["persistence"])
    stack = built[ServerlessConcern.PERSISTENCE]
    assert (stack.account, stack.region) == ("111111111111", "eu-west-1")


def test_shared_tags_reach_resources_of_a_subclass(tenant):
    class Persistence(PersistenceStack):
        def __init__(self, scope, stack_id, **kwargs):
            super().__init__(scope, stack_id, **kwargs)
            dynamodb.Table(self, "T", partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING))

    app = App()
    ServerlessStacks.build(app, tenant, ["persistence"], stack_types={"persistence": Persistence})
    template = Template.from_json(app.synth().stacks[0].template)
    tags = next(iter(template.find_resources("AWS::DynamoDB::Table").values()))["Properties"]["Tags"]
    assert {(t["Key"], t["Value"]) for t in tags} == {("company", "acme"), ("product", "demo"), ("environment", "dev")}


# Requirement: The dependency order is fixed
def test_all_five_concerns_are_listed_in_dependency_order(tenant):
    app = App()
    ServerlessStacks.build(app, tenant, list(reversed(ALL)))  # the request order does not matter
    names = _names(app)
    position = {c: names.index(f"acme-demo-dev-{c}") for c in ALL}
    assert position["persistence"] < position["compute"]
    assert position["messaging"] < position["compute"]
    assert position["compute"] < position["api"]


def test_dependencies_are_exactly_the_fixed_edges(tenant):
    built = ServerlessStacks.build(App(), tenant, ALL)
    deps = {c: {d.node.id for d in s.dependencies} for c, s in built.items()}
    assert deps[ServerlessConcern.PERSISTENCE] == set()
    assert deps[ServerlessConcern.MESSAGING] == set()
    assert deps[ServerlessConcern.COMPUTE] == {"acme-demo-dev-persistence", "acme-demo-dev-messaging"}
    assert deps[ServerlessConcern.API] == {"acme-demo-dev-compute"}
    assert deps[ServerlessConcern.OBSERVABILITY] == set()


def test_observability_stays_independent_even_with_everything_built(tenant):
    built = ServerlessStacks.build(App(), tenant, ALL)
    observability = built[ServerlessConcern.OBSERVABILITY]
    assert list(observability.dependencies) == []
    assert all(observability not in s.dependencies for s in built.values())


def test_compute_depends_only_on_what_was_requested(tenant):
    built = ServerlessStacks.build(App(), tenant, ["persistence", "compute"])
    assert {d.node.id for d in built[ServerlessConcern.COMPUTE].dependencies} == {"acme-demo-dev-persistence"}


def test_api_without_compute_raises_and_names_the_missing_concern(tenant):
    with pytest.raises(ValueError) as err:
        ServerlessStacks.build(App(), tenant, ["persistence", "api"])
    assert "compute" in str(err.value) and "api" in str(err.value)


def test_a_failed_build_leaves_the_app_without_stacks(tenant):
    app = App()
    with pytest.raises(ValueError):
        ServerlessStacks.build(app, tenant, ["api"])
    assert len(app.node.children) == 0


def test_a_circular_dependency_added_by_a_consumer_is_refused_by_cdk(tenant):
    """CDK raises when the edge is added, which is earlier than synth."""
    built = ServerlessStacks.build(App(), tenant, ["persistence", "compute"])
    with pytest.raises(Exception, match="(?i)cycl"):
        built[ServerlessConcern.PERSISTENCE].add_dependency(built[ServerlessConcern.COMPUTE])


# Requirement: No CloudFormation exports
def _exports(app):
    found = []
    for stack in app.synth().stacks:
        for key, out in (stack.template.get("Outputs") or {}).items():
            if "Export" in out:
                found.append((stack.stack_name, key))
    return found


class _Compute(ComputeStack):
    def __init__(self, scope, stack_id, **kwargs):
        super().__init__(scope, stack_id, **kwargs)
        fn = lambda_.Function(
            self, "Fn", runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler",
            code=lambda_.Code.from_inline("def handler(e, c): return 1"),
        )
        SsmArnPublisher(self, "Arn", parameter_name=ssm_parameter_name("acme", "fn-arn", "x"), value=fn.function_arn)


class _Api(ApiStack):
    def __init__(self, scope, stack_id, **kwargs):
        super().__init__(scope, stack_id, **kwargs)
        arn = SsmArnReader(self, "Arn", parameter_name=ssm_parameter_name("acme", "fn-arn", "x")).value
        sns.Topic(self, "T", display_name=arn)


class _Persistence(PersistenceStack):
    def __init__(self, scope, stack_id, **kwargs):
        super().__init__(scope, stack_id, **kwargs)
        dynamodb.Table(self, "T", partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING))


def test_fixture_of_five_stacks_has_no_export(tenant):
    app = App()
    ServerlessStacks.build(
        app, tenant, ALL,
        stack_types={"persistence": _Persistence, "compute": _Compute, "api": _Api},
    )
    assert len(app.synth().stacks) == 5
    assert _exports(app) == []


def test_the_export_check_is_not_vacuous(tenant):
    """A direct cross stack reference makes CDK emit an export; the check must see it."""
    app = App()
    env = Environment(account="111111111111", region="eu-west-1")
    a, b = Stack(app, "A", env=env), Stack(app, "B", env=env)
    table = dynamodb.Table(a, "T", partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING))
    sns.Topic(b, "Topic", display_name=table.table_name)
    assert _exports(app) != []


def test_export_value_is_refused_on_a_layout_stack(tenant):
    built = ServerlessStacks.build(App(), tenant, ["persistence"], stack_types={"persistence": _Persistence})
    stack = built[ServerlessConcern.PERSISTENCE]
    with pytest.raises(ValueError, match="export"):
        stack.export_value(stack.node.find_child("T").node.default_child.ref)


def test_an_output_with_an_export_name_on_a_layout_stack_fails_at_synth(tenant):
    app = App()
    built = ServerlessStacks.build(app, tenant, ["persistence"])
    CfnOutput(built[ServerlessConcern.PERSISTENCE], "Out", value=Aws.REGION, export_name="shared-region")
    with pytest.raises(Exception, match="(?i)export"):
        app.synth()


# Requirement: The layout is guarded
def find_misplaced_stacks(root: pathlib.Path):
    """Files under root that hold a class deriving from a *Stack base outside stacks/<kind>/<concern>_stack/."""
    misplaced = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        holds_stack = any(
            isinstance(node, ast.ClassDef)
            and any((getattr(b, "id", None) or getattr(b, "attr", "")).endswith("Stack") for b in node.bases)
            for node in ast.walk(tree)
        )
        if not holds_stack:
            continue
        parts = path.relative_to(root).parts
        in_layout = len(parts) == 4 and parts[0] == "stacks" and parts[2].endswith("_stack") and parts[3] == "component.py"
        if not in_layout:
            misplaced.append(path.relative_to(root).as_posix())
    return misplaced


def test_repository_has_no_misplaced_stack():
    assert find_misplaced_stacks(SRC) == []


def test_guard_fails_and_names_a_stack_planted_outside_the_layout(tmp_path):
    (tmp_path / "stacks" / "serverless" / "compute_stack").mkdir(parents=True)
    (tmp_path / "stacks" / "serverless" / "compute_stack" / "component.py").write_text("class A(Stack): pass\n")
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / "rogue.py").write_text("from aws_cdk import Stack\nclass Rogue(Stack):\n    pass\n")
    (tmp_path / "stacks" / "serverless" / "loose.py").write_text("import aws_cdk as cdk\nclass L(cdk.Stack): pass\n")
    assert find_misplaced_stacks(tmp_path) == ["packages/rogue.py", "stacks/serverless/loose.py"]


def test_guard_ignores_a_module_without_a_stack(tmp_path):
    (tmp_path / "helper.py").write_text("class Helper:\n    pass\n")
    assert find_misplaced_stacks(tmp_path) == []


def test_layout_doc_names_the_five_concerns_and_the_order():
    doc = (pathlib.Path(__file__).resolve().parents[2] / "docs" / "stack-layout.md").read_text(encoding="utf-8")
    for concern in ALL:
        assert f"`{concern}`" in doc
    assert "add_dependency" in doc
