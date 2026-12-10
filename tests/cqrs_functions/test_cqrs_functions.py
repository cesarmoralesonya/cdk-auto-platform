"""Behaviour of CqrsFunctions: which functions exist, who is called, what the role holds, which ids are used."""

import pytest
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Template

from cdk_auto_platform.modules.custom_lambda.infrastructure import (
    LambdaConfig,
    LambdaParams,
    LambdaPlatform,
    LambdaPug,
)
from cdk_auto_platform.packages.cqrs_functions.declarations import (
    FeatureDeclaration,
    FunctionDeclaration,
    TableAccess,
)
from cdk_auto_platform.packages.cqrs_functions.feature_site import FeatureKind, FeatureSite
from cdk_auto_platform.packages.cqrs_functions.functions import CqrsFunctions

from tests.cqrs_functions.factories import feature


def _build(stack, tenant, features, build_kwargs, **extra):
    return CqrsFunctions(stack, tenant, features, **{**build_kwargs, **extra})


def _functions(stack):
    return Template.from_stack(stack).find_resources("AWS::Lambda::Function")


# Requirement: one function per command and per query


def test_feature_with_both_has_two_functions(stack, tenant, build_kwargs):
    built = _build(stack, tenant, [feature("billing", "invoices")], build_kwargs)
    assert len(_functions(stack)) == 2
    assert list(built.commands) == ["billing_invoices"]
    assert list(built.queries) == ["billing_invoices"]


@pytest.mark.parametrize(
    "command, query, commands, queries",
    [(False, True, [], ["billing_x"]), (True, False, ["billing_x"], [])],
    ids=["query only", "command only"],
)
def test_feature_with_one_kind_has_one_function(stack, tenant, build_kwargs, command, query, commands, queries):
    built = _build(stack, tenant, [feature("billing", "x", command=command, query=query)], build_kwargs)
    assert len(_functions(stack)) == 1
    assert list(built.commands) == commands
    assert list(built.queries) == queries


def test_a_feature_declaring_neither_raises():
    with pytest.raises(ValueError, match="billing/none"):
        FeatureDeclaration(domain="billing", feature="none")


def test_no_features_raises(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="at least one feature"):
        _build(stack, tenant, [], build_kwargs)


def test_function_names_follow_the_tenant_and_the_site(stack, tenant, build_kwargs):
    _build(stack, tenant, [feature("billing", "invoices")], build_kwargs)
    names = sorted(r["Properties"]["FunctionName"] for r in _functions(stack).values())
    assert names == ["acme-demo-dev-billing-invoices-commands", "acme-demo-dev-billing-invoices-queries"]


def test_memory_and_timeout_come_from_the_kind_and_can_be_overridden(stack, tenant, build_kwargs):
    heavy = FeatureDeclaration(
        domain="billing",
        feature="heavy",
        command=FunctionDeclaration(memory_mb=1024, timeout_seconds=60),
        query=FunctionDeclaration(),
    )
    _build(stack, tenant, [feature("billing", "plain"), heavy], build_kwargs)
    by_name = {r["Properties"]["FunctionName"]: r["Properties"] for r in _functions(stack).values()}
    assert by_name["acme-demo-dev-billing-plain-commands"]["MemorySize"] == 256
    assert by_name["acme-demo-dev-billing-plain-commands"]["Timeout"] == 10
    assert by_name["acme-demo-dev-billing-plain-queries"]["MemorySize"] == 128
    assert by_name["acme-demo-dev-billing-heavy-commands"]["MemorySize"] == 1024
    assert by_name["acme-demo-dev-billing-heavy-commands"]["Timeout"] == 60
    assert by_name["acme-demo-dev-billing-heavy-queries"]["MemorySize"] == 128


def test_an_override_outside_the_lambda_limits_raises(stack, tenant, build_kwargs):
    bad = FeatureDeclaration(domain="a", feature="b", command=FunctionDeclaration(timeout_seconds=901))
    with pytest.raises(ValueError):
        _build(stack, tenant, [bad], build_kwargs)


def test_tracing_is_active_by_default(stack, tenant, build_kwargs):
    _build(stack, tenant, [feature("billing", "invoices")], build_kwargs)
    for resource in _functions(stack).values():
        assert resource["Properties"]["TracingConfig"] == {"Mode": "Active"}


# Requirement: the hook is called once per function


def test_hook_is_called_once_per_function_with_distinct_sites(stack, tenant, build_kwargs):
    calls = []
    features = [feature("billing", "invoices"), feature("billing", "payouts"), feature("catalog", "items")]
    built = _build(stack, tenant, features, build_kwargs, hook=lambda site, fn: calls.append((site, fn)))
    assert len(calls) == 6
    assert len({site for site, _ in calls}) == 6
    registries = {FeatureKind.COMMAND: built.commands, FeatureKind.QUERY: built.queries}
    assert all(registries[s.kind][f"{s.domain}_{s.feature}"] is fn for s, fn in calls)


def test_hook_receives_the_function_of_its_own_site(stack, tenant, build_kwargs):
    def hook(site, fn):
        assert fn.function_name  # a token for the physical name, present on every function
        assert site.kind.suffix in fn.node.id

    _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, hook=hook)


def _grant_send_message_to_invoice_commands(site, fn):
    if site == FeatureSite("billing", "invoices", FeatureKind.COMMAND):
        fn.add_to_role_policy(iam.PolicyStatement(actions=["sqs:SendMessage"], resources=["*"]))


def test_a_grant_made_in_the_hook_lands_on_one_function_only(stack, tenant, build_kwargs):
    features = [feature("billing", "invoices"), feature("billing", "payouts")]
    _build(stack, tenant, features, build_kwargs, hook=_grant_send_message_to_invoice_commands)
    policies = Template.from_stack(stack).find_resources("AWS::IAM::Policy")
    assert len([p for p in policies.values() if _holds(p, "sqs:SendMessage")]) == 1


def test_a_hook_that_is_not_callable_raises(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="hook"):
        _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, hook="grant")


def test_nothing_is_created_when_the_hook_is_invalid(stack, tenant, build_kwargs):
    with pytest.raises(ValueError):
        _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, hook=42)
    assert _functions(stack) == {}


# Requirement: the default role is minimal


def _as_list(value):
    return [value] if isinstance(value, str) else value


def _statements(policy_resource):
    statements = policy_resource["Properties"]["PolicyDocument"]["Statement"]
    return [{**s, "Action": _as_list(s["Action"])} for s in statements]


def _actions(policy_resource):
    return {a for s in _statements(policy_resource) for a in s["Action"]}


def _resources(policy_resource):
    return [str(r) for s in _statements(policy_resource) for r in s["Resource"]]


def _holds(policy_resource, action):
    return action in _actions(policy_resource)


def test_role_with_no_hook_holds_only_logs_and_read_on_the_declared_table(stack, tenant, build_kwargs, table):
    decl = FeatureDeclaration(
        domain="billing",
        feature="reports",
        query=FunctionDeclaration(tables=(TableAccess(table),)),
    )
    _build(stack, tenant, [decl], build_kwargs, tracing=lambda_.Tracing.DISABLED)
    template = Template.from_stack(stack)
    roles = template.find_resources("AWS::IAM::Role")
    (function_role,) = roles.values()
    assert len(function_role["Properties"]["ManagedPolicyArns"]) == 1  # the basic execution role: log writes
    policies = template.find_resources("AWS::IAM::Policy")
    assert len(policies) == 1
    (policy,) = policies.values()
    allowed = {
        "dynamodb:BatchGetItem",
        "dynamodb:GetRecords",
        "dynamodb:GetShardIterator",
        "dynamodb:Query",
        "dynamodb:GetItem",
        "dynamodb:Scan",
        "dynamodb:ConditionCheckItem",
        "dynamodb:DescribeTable",
    }
    assert _actions(policy) <= allowed  # CDK puts the stream actions in a second statement on the same table
    assert all("Orders" in r for r in _resources(policy))


def test_a_function_without_tables_has_no_inline_policy_at_all(stack, tenant, build_kwargs):
    _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, tracing=lambda_.Tracing.DISABLED)
    assert Template.from_stack(stack).find_resources("AWS::IAM::Policy") == {}


def test_tracing_adds_only_the_trace_write_actions(stack, tenant, build_kwargs):
    _build(stack, tenant, [feature("billing", "invoices", query=False)], build_kwargs)
    policies = Template.from_stack(stack).find_resources("AWS::IAM::Policy")
    actions = {a for p in policies.values() for a in _actions(p)}
    assert actions == {"xray:PutTraceSegments", "xray:PutTelemetryRecords"}


def test_write_access_is_granted_only_when_a_command_declares_it(stack, tenant, build_kwargs, table):
    decl = FeatureDeclaration(
        domain="billing",
        feature="invoices",
        command=FunctionDeclaration(tables=(TableAccess(table, write=True),)),
        query=FunctionDeclaration(tables=(TableAccess(table),)),
    )
    _build(stack, tenant, [decl], build_kwargs, tracing=lambda_.Tracing.DISABLED)
    policies = Template.from_stack(stack).find_resources("AWS::IAM::Policy")
    writers = [k for k, p in policies.items() if _holds(p, "dynamodb:PutItem")]
    assert len(writers) == 1
    assert "ommands" in writers[0]


def test_a_query_that_declares_write_access_raises(table):
    with pytest.raises(ValueError, match="billing/invoices.*query.*write"):
        FeatureDeclaration(
            domain="billing",
            feature="invoices",
            query=FunctionDeclaration(tables=(TableAccess(table, write=True),)),
        )


def test_reserved_concurrency_is_set_only_when_declared(stack, tenant, build_kwargs):
    decl = FeatureDeclaration(
        domain="billing",
        feature="invoices",
        command=FunctionDeclaration(reserved_concurrency=5),
        query=FunctionDeclaration(),
    )
    _build(stack, tenant, [decl], build_kwargs)
    by_name = {r["Properties"]["FunctionName"]: r["Properties"] for r in _functions(stack).values()}
    assert by_name["acme-demo-dev-billing-invoices-commands"]["ReservedConcurrentExecutions"] == 5
    assert "ReservedConcurrentExecutions" not in by_name["acme-demo-dev-billing-invoices-queries"]


@pytest.mark.parametrize("bad", [0, -1, True])
def test_reserved_concurrency_must_be_a_positive_integer(bad):
    with pytest.raises(ValueError, match="reserved_concurrency"):
        FunctionDeclaration(reserved_concurrency=bad)


# Environment


def test_environment_is_merged_base_then_site_then_declaration(stack, tenant, build_kwargs):
    decl = FeatureDeclaration(
        domain="billing",
        feature="invoices",
        command=FunctionDeclaration(environment={"FEATURE_FLAG": "on"}),
        query=FunctionDeclaration(),
    )
    _build(
        stack,
        tenant,
        [decl],
        build_kwargs,
        base_environment={"STAGE": "dev"},
        environment_for=lambda site: {"SERVICE": f"{site.domain}-{site.feature}-{site.kind.value}"},
    )
    by_name = {r["Properties"]["FunctionName"]: r["Properties"]["Environment"]["Variables"] for r in _functions(stack).values()}
    assert by_name["acme-demo-dev-billing-invoices-commands"] == {
        "STAGE": "dev",
        "SERVICE": "billing-invoices-command",
        "FEATURE_FLAG": "on",
    }
    assert by_name["acme-demo-dev-billing-invoices-queries"] == {"STAGE": "dev", "SERVICE": "billing-invoices-query"}


def test_declared_tables_can_publish_their_name_to_the_environment(stack, tenant, build_kwargs, table):
    decl = FeatureDeclaration(
        domain="billing",
        feature="reports",
        query=FunctionDeclaration(tables=(TableAccess(table, env_name="ORDERS_TABLE"),)),
    )
    _build(stack, tenant, [decl], build_kwargs)
    (resource,) = _functions(stack).values()
    assert "ORDERS_TABLE" in resource["Properties"]["Environment"]["Variables"]


def test_a_table_env_name_that_collides_raises(stack, tenant, build_kwargs, table):
    decl = FeatureDeclaration(
        domain="billing",
        feature="reports",
        query=FunctionDeclaration(tables=(TableAccess(table, env_name="STAGE"),)),
    )
    with pytest.raises(ValueError, match="billing/reports.*STAGE"):
        _build(stack, tenant, [decl], build_kwargs, base_environment={"STAGE": "dev"})


def test_the_base_environment_is_not_mutated(stack, tenant, build_kwargs):
    base = {"STAGE": "dev"}
    _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, base_environment=base, environment_for=lambda s: {"X": "1"})
    assert base == {"STAGE": "dev"}


# Requirement: a duplicate feature raises


def test_duplicate_feature_raises_and_names_both(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="billing/invoices"):
        _build(stack, tenant, [feature("billing", "invoices"), feature("billing", "invoices", command=False)], build_kwargs)
    assert _functions(stack) == {}


def test_same_feature_name_in_two_domains_is_not_a_duplicate(stack, tenant, build_kwargs):
    _build(stack, tenant, [feature("billing", "items"), feature("catalog", "items")], build_kwargs)
    assert len(_functions(stack)) == 4


def test_two_sites_that_resolve_to_one_function_name_raise(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="same function name"):
        _build(stack, tenant, [feature("a", "b"), feature("c", "d")], build_kwargs, name_for=lambda site: "shared")


def test_a_function_name_over_the_lambda_limit_raises_at_synth(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="64"):
        _build(stack, tenant, [feature("billing", "x" * 60)], build_kwargs)


# Requirement: logical ids are stable


def _logical_ids(stack):
    return sorted(_functions(stack))


def test_logical_ids_come_from_parameters(stack, tenant, build_kwargs):
    ids = {"billing/invoices/command": "InvoicesCommandsFn", "billing/invoices/query": "InvoicesQueriesFn"}
    _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, logical_ids=ids)
    assert _logical_ids(stack) == ["InvoicesCommandsFn", "InvoicesQueriesFn"]


def test_without_parameters_the_ids_equal_those_of_a_direct_pug(tenant, build_kwargs, code_dir):
    from aws_cdk import App, Environment, Stack

    env = Environment(account="111111111111", region="eu-west-1")
    direct = Stack(App(), "S", env=env)
    LambdaPug(
        direct,
        tenant,
        LambdaParams(
            lambda_name="billing-invoices-commands",
            lambda_platform=LambdaPlatform.CODE,
            relative_path=code_dir,
            lambda_config=LambdaConfig(memory_size_mb=256, timeout_seconds=10),
        ),
    )
    packaged = Stack(App(), "S", env=env)
    CqrsFunctions(packaged, tenant, [feature("billing", "invoices", query=False)], **build_kwargs)
    assert _logical_ids(packaged) == _logical_ids(direct)


def test_a_logical_id_for_an_unknown_site_raises(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="billing/ghost/command"):
        _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, logical_ids={"billing/ghost/command": "X"})


def test_two_sites_with_one_logical_id_raise(stack, tenant, build_kwargs):
    ids = {"billing/invoices/command": "Same", "billing/invoices/query": "Same"}
    with pytest.raises(ValueError, match="Same"):
        _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, logical_ids=ids)


# Spike (task 1.2): three helpers of the shape iden-q attaches, expressed through the hook, equal the same
# statements attached directly to a function built by the pug.


def _secret_read(site, fn):
    from aws_cdk import aws_secretsmanager as sm

    sm.Secret.from_secret_name_v2(fn, "Imported", "shared/thing").grant_read(fn)


def _stream_put(site, fn):
    fn.add_to_role_policy(
        iam.PolicyStatement(
            sid="PutToStreams",
            actions=["kinesis:PutRecord", "kinesis:PutRecords"],
            resources=["arn:aws:kinesis:eu-west-1:111111111111:stream/events-dev"],
        )
    )


def _parameter_read(site, fn):
    fn.add_to_role_policy(
        iam.PolicyStatement(actions=["ssm:GetParameter"], resources=["arn:aws:ssm:eu-west-1:111111111111:parameter/app/flag"])
    )


def _policy_statements(stack):
    policies = Template.from_stack(stack).find_resources("AWS::IAM::Policy")
    return sorted(
        (str(s["Action"]), str(s["Resource"]), s.get("Sid", "")) for p in policies.values() for s in _statements(p)
    )


def test_three_product_style_helpers_through_the_hook_equal_direct_grants(tenant, build_kwargs, code_dir, table):
    from aws_cdk import App, Environment, Stack

    env = Environment(account="111111111111", region="eu-west-1")
    helpers = (_secret_read, _stream_put, _parameter_read)

    hooked = Stack(App(), "S", env=env)
    via_hook = CqrsFunctions(
        hooked,
        tenant,
        [feature("billing", "invoices", query=False)],
        hook=lambda site, fn: [helper(site, fn) for helper in helpers],
        tracing=lambda_.Tracing.DISABLED,
        **build_kwargs,
    )
    assert via_hook.commands

    direct = Stack(App(), "S", env=env)
    function = LambdaPug(
        direct,
        tenant,
        LambdaParams(
            lambda_name="billing-invoices-commands",
            lambda_platform=LambdaPlatform.CODE,
            relative_path=code_dir,
            lambda_config=LambdaConfig(memory_size_mb=256, timeout_seconds=10),
            tracing=lambda_.Tracing.DISABLED,
        ),
    ).play()
    for helper in helpers:
        helper(None, function)

    assert _policy_statements(hooked) == _policy_statements(direct)
    assert len(_policy_statements(hooked)) >= 3


# Corner cases found in review


def test_a_generator_of_features_is_read_once_and_fully(stack, tenant, build_kwargs):
    built = _build(stack, tenant, (feature("billing", n) for n in ("a", "b")), build_kwargs)
    assert sorted(built.commands) == ["billing_a", "billing_b"]


@pytest.mark.parametrize("features", ["billing", [object()]], ids=["a string", "a foreign object"])
def test_features_of_the_wrong_type_raise(stack, tenant, build_kwargs, features):
    with pytest.raises(ValueError, match="features must"):
        _build(stack, tenant, features, build_kwargs)


@pytest.mark.parametrize("domain, name", [("a/b", "c"), ("a", "b/c"), ("", "c"), ("a", "")])
def test_names_with_a_slash_or_empty_raise(domain, name):
    with pytest.raises(ValueError):
        FeatureDeclaration(domain=domain, feature=name, query=FunctionDeclaration())


def test_environment_values_must_be_strings(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="strings.*PORT"):
        _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, base_environment={"PORT": 8080})


def test_an_exception_in_the_hook_propagates(stack, tenant, build_kwargs):
    def hook(site, fn):
        raise RuntimeError("grant failed")

    with pytest.raises(RuntimeError, match="grant failed"):
        _build(stack, tenant, [feature("billing", "invoices")], build_kwargs, hook=hook)


def test_a_name_with_a_character_the_service_refuses_raises(stack, tenant, build_kwargs):
    with pytest.raises(ValueError, match="character"):
        _build(stack, tenant, [feature("billing", "inv oices")], build_kwargs)
