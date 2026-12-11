"""Construct path of LambdaObservability (change add-lambda-observability-construct-path)."""

import copy

import pytest
from aws_cdk import App, Aspects, Stack
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Template

from cdk_auto_platform.packages.lambda_observability.observability import LambdaObservability
from tests.lambda_observability.path_fixtures import PATH_KEY, default_fixture, default_template, function, path_stack

HAND = "hand_built"
KINDS = ("Errors", "Throttles", "Duration")


def resources(stack: Stack) -> dict:
    return Template.from_stack(stack).to_json()["Resources"]


def paths(stack: Stack) -> dict:
    """Reported path of every resource of the stack: {logical id: path}."""
    return {k: v["Metadata"][PATH_KEY] for k, v in resources(stack).items() if "Metadata" in v}


def reported(stack: Stack, kind: str) -> list:
    return sorted(v["Metadata"][PATH_KEY] for v in resources(stack).values() if v["Type"] == kind)


def without_metadata(items: dict) -> dict:
    out = copy.deepcopy(items)
    for resource in out.values():
        resource.pop("Metadata", None)
    return out


def product(stack: Stack, construct_id: str = "Default", **kwargs) -> LambdaObservability:
    """The measured product layout: one literal function, one kind, a stated id, no dashboard."""
    return LambdaObservability(
        stack,
        construct_id,
        functions=[function(stack, "jwt-authorizer")],
        alarm_kinds=["Errors"],
        alarm_ids={"Errors": "errors"},
        dashboard=False,
        **kwargs,
    )


# Requirement: The default layout is the 2.6.0 one


def test_naming_the_default_explicitly_gives_the_same_template():
    expected = default_template()
    assert default_template(construct_path="nested") == expected
    from cdk_auto_platform.packages.lambda_observability import LambdaObservabilityConstructPath

    assert default_template(construct_path=LambdaObservabilityConstructPath.NESTED) == expected


def test_the_default_carries_no_new_node_and_no_aspect():
    stack = path_stack()
    obs = default_fixture(stack)
    assert not Aspects.of(obs).all
    assert all(not type(c).__name__.startswith("_") for c in obs.node.children)
    assert obs.node.validate() == []


def test_the_enum_and_the_string_are_the_same_option():
    from cdk_auto_platform.packages.lambda_observability import LambdaObservabilityConstructPath

    assert LambdaObservabilityConstructPath("hand_built") is LambdaObservabilityConstructPath.HAND_BUILT
    assert default_template(construct_path=LambdaObservabilityConstructPath.HAND_BUILT) == default_template(construct_path=HAND)


# Requirement: The hand built construct path can be restored for the alarms


def test_the_measured_product_layout_reports_the_alarm_without_the_id():
    stack = path_stack()
    product(stack, construct_path=HAND)
    assert reported(stack, "AWS::CloudWatch::Alarm") == ["S/jwt-authorizer-errors/Resource"]


def test_the_logical_id_equals_the_nested_one():
    hand, nested = path_stack(), path_stack()
    product(hand, construct_path=HAND)
    product(nested, construct_path="nested")
    assert set(paths(hand)) == set(paths(nested))
    assert reported(nested, "AWS::CloudWatch::Alarm") == ["S/Default/jwt-authorizer-errors/Resource"]


def test_the_alarm_equals_one_built_directly_in_the_stack_metadata_included():
    hand, direct = path_stack(), path_stack()
    fn = function(hand, "jwt-authorizer")
    LambdaObservability(
        hand, "Default", functions=[fn], alarm_kinds=["Errors"], alarm_ids={"Errors": "errors"}, dashboard=False,
        construct_path=HAND,
    )
    dfn = function(direct, "jwt-authorizer")
    cloudwatch.Alarm(
        direct,
        "jwt-authorizer-errors",
        metric=dfn.metric_errors(period=__import__("aws_cdk").Duration.minutes(5), statistic="Sum"),
        threshold=1,
        evaluation_periods=1,
        comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        alarm_description="Errors for the Lambda function jwt-authorizer",
    )
    mine = {k: v for k, v in resources(hand).items() if v["Type"] == "AWS::CloudWatch::Alarm"}
    theirs = {k: v for k, v in resources(direct).items() if v["Type"] == "AWS::CloudWatch::Alarm"}
    assert mine == theirs


def test_every_kind_reports_its_default_id_without_the_construct_id():
    stack = path_stack()
    default_fixture(stack, construct_path=HAND)
    assert reported(stack, "AWS::CloudWatch::Alarm") == sorted(
        f"S/{fn}-{kind}/Resource" for fn in ("alpha", "beta") for kind in KINDS
    )


def test_a_resource_added_after_construction_is_rewritten_too():
    stack = path_stack()
    obs = default_fixture(stack, construct_path=HAND)
    cloudwatch.Alarm(
        obs, "Extra", metric=cloudwatch.Metric(namespace="N", metric_name="M"), threshold=1, evaluation_periods=1
    )
    assert "S/Extra/Resource" in reported(stack, "AWS::CloudWatch::Alarm")
    assert not any("/Obs/" in p for p in paths(stack).values())


def test_without_path_metadata_none_is_added():
    hand, nested = path_stack(enabled=False), path_stack(enabled=False)
    default_fixture(hand, construct_path=HAND)
    default_fixture(nested)
    assert resources(hand) == resources(nested)
    assert not paths(hand)


# Requirement: The option covers the default dashboard


def test_the_dashboard_reports_the_path_of_one_built_in_the_stack():
    stack = path_stack()
    default_fixture(stack, construct_path=HAND)
    assert reported(stack, "AWS::CloudWatch::Dashboard") == ["S/Dashboard/Resource"]


def test_no_dashboard_leaves_only_the_alarms():
    stack = path_stack()
    default_fixture(stack, construct_path=HAND, dashboard=False)
    assert reported(stack, "AWS::CloudWatch::Dashboard") == []
    assert len(reported(stack, "AWS::CloudWatch::Alarm")) == 6


# Requirement: The option never changes a logical id, a property or an action


@pytest.mark.parametrize("construct_id", ["Default", "Obs"])
def test_logical_ids_and_properties_are_unchanged(construct_id):
    nested, hand = path_stack(), path_stack()
    default_fixture(nested, construct_id)
    default_fixture(hand, construct_id, construct_path=HAND)
    assert set(resources(nested)) == set(resources(hand))
    assert without_metadata(resources(nested)) == without_metadata(resources(hand))
    assert paths(nested) != paths(hand)


def test_no_alarms_with_a_dashboard_rewrites_the_dashboard_only():
    stack = path_stack()
    obs = LambdaObservability(
        stack, "Obs", functions=[function(stack, "alpha")], no_alarms_reason="Monitored elsewhere.", construct_path=HAND
    )
    assert reported(stack, "AWS::CloudWatch::Dashboard") == ["S/Dashboard/Resource"]
    assert reported(stack, "AWS::CloudWatch::Alarm") == []
    assert obs.no_alarms_reason == "Monitored elsewhere."


def test_nothing_owned_is_accepted_as_a_no_op():
    stack = path_stack()
    LambdaObservability(
        stack,
        "Obs",
        functions=[function(stack, "alpha")],
        no_alarms_reason="Monitored elsewhere.",
        dashboard=False,
        construct_path=HAND,
    )
    assert not any(v["Type"].startswith("AWS::CloudWatch") for v in resources(stack).values())


def test_the_other_options_keep_their_effect():
    kwargs = dict(
        alarm_kinds=["Errors", "Duration"],
        alarm_ids={"Errors": "e"},
        alarm_name=lambda key, kind: f"{key}:{kind}",
        alarm_description=lambda key, kind: f"{kind} of {key}",
        dashboard_name="dash",
    )
    nested, hand = path_stack(), path_stack()
    default_fixture(nested, **kwargs)
    default_fixture(hand, construct_path=HAND, **kwargs)
    assert without_metadata(resources(nested)) == without_metadata(resources(hand))
    assert "S/alpha-e/Resource" in reported(hand, "AWS::CloudWatch::Alarm")


# Requirement: An unknown or colliding path configuration fails closed


@pytest.mark.parametrize("bad", ["flat", "", None, True, 3, "Nested", ["nested"]])
def test_an_unknown_construct_path_raises_naming_it_and_both_values_and_leaves_no_child(bad):
    stack = path_stack()
    with pytest.raises(ValueError) as err:
        LambdaObservability(stack, "Obs", functions=[function(stack, "alpha")], construct_path=bad)
    text = str(err.value)
    assert "construct_path" in text and "'nested'" in text and "'hand_built'" in text
    assert stack.node.try_find_child("Obs") is None


def test_a_sibling_dashboard_fails_synth_naming_the_path_and_the_ways_out():
    stack = path_stack()
    default_fixture(stack, construct_path=HAND)
    cloudwatch.Dashboard(stack, "Dashboard")
    with pytest.raises(Exception) as err:
        resources(stack)
    text = str(err.value)
    assert "S/Dashboard/Resource" in text and "dashboard=False" in text and "nested" in text and "Obs" in text


def test_a_sibling_collision_does_not_fail_with_the_default_layout():
    stack = path_stack()
    default_fixture(stack)
    cloudwatch.Dashboard(stack, "Dashboard")
    resources(stack)


def test_a_hand_built_alarm_with_the_same_id_fails_synth():
    stack = path_stack()
    default_fixture(stack, construct_path=HAND)
    cloudwatch.Alarm(
        stack,
        "alpha-Errors",
        metric=cloudwatch.Metric(namespace="N", metric_name="M"),
        threshold=1,
        evaluation_periods=1,
    )
    with pytest.raises(Exception) as err:
        resources(stack)
    assert "S/alpha-Errors/Resource" in str(err.value)


def test_two_instances_reporting_one_path_fail_synth_naming_both_ids_and_the_path():
    stack = path_stack()
    fns = [function(stack, "alpha")]
    LambdaObservability(stack, "Default", functions=fns, construct_path=HAND)
    LambdaObservability(stack, "Extra", functions=fns, construct_path=HAND)
    with pytest.raises(Exception) as err:
        resources(stack)
    text = str(err.value)
    assert "Default" in text and "Extra" in text and "S/alpha-Errors/Resource" in text


def test_two_instances_with_distinct_paths_synthesise():
    stack = path_stack()
    first = LambdaObservability(stack, "Default", functions=[function(stack, "alpha")], construct_path=HAND)
    LambdaObservability(
        stack,
        "Extra",
        functions=first_functions(stack),
        alarm_ids={"Errors": "e", "Throttles": "t", "Duration": "d"},
        dashboard=False,
        construct_path=HAND,
    )
    found = list(paths(stack).values())
    assert len(found) == len(set(found))


def first_functions(stack: Stack) -> list:
    return [stack.node.find_child("alpha")]


def test_a_hand_built_and_a_nested_instance_do_not_collide_through_the_id_level():
    stack = path_stack()
    fns = [function(stack, "alpha")]
    LambdaObservability(stack, "Default", functions=fns, construct_path=HAND)
    LambdaObservability(stack, "Extra", functions=fns, alarm_ids={"Errors": "e", "Throttles": "t", "Duration": "d"},
                        dashboard=False)
    resources(stack)


def test_the_collision_checks_stay_quiet_without_path_metadata():
    stack = path_stack(enabled=False)
    fns = [function(stack, "alpha")]
    LambdaObservability(stack, "Default", functions=fns, construct_path=HAND)
    LambdaObservability(stack, "Extra", functions=fns, construct_path=HAND)
    resources(stack)


def test_the_dashboard_equals_one_built_directly_in_the_stack_metadata_included():
    hand, direct = path_stack(), path_stack()
    obs = default_fixture(hand, "Default", construct_path=HAND)
    cloudwatch.Dashboard(direct, "Dashboard", widgets=[[cloudwatch.TextWidget(markdown="x")]])
    mine = next(v for k, v in resources(hand).items() if v["Type"] == "AWS::CloudWatch::Dashboard")
    theirs = next(v for k, v in resources(direct).items() if v["Type"] == "AWS::CloudWatch::Dashboard")
    assert mine["Metadata"] == theirs["Metadata"] == {PATH_KEY: "S/Dashboard/Resource"}
    assert obs.dashboard is not None
    assert [k for k, v in resources(hand).items() if v["Type"] == "AWS::CloudWatch::Dashboard"] == [
        k for k, v in resources(direct).items() if v["Type"] == "AWS::CloudWatch::Dashboard"
    ]


def test_the_library_pair_equals_the_measured_product_pair():
    stack = path_stack()
    product(stack, construct_path=HAND)
    assert paths(stack)["jwtauthorizererrors0701E2D2"] == "S/jwt-authorizer-errors/Resource"


# Collision behaviours pinned after the independent corner case review


def collision_messages(stack: Stack) -> list:
    """The validation messages of the stack, one per line of the synth error."""
    with pytest.raises(Exception) as err:
        resources(stack)
    return str(err.value).splitlines()


def test_a_shared_collision_is_reported_once_by_the_instance_that_sorts_first():
    stack = path_stack()
    fns = [function(stack, "alpha")]
    kinds = {"alarm_kinds": ["Errors"], "dashboard": False, "construct_path": HAND}
    LambdaObservability(stack, "Default", functions=fns, **kinds)
    LambdaObservability(stack, "Extra", functions=fns, **kinds)
    found = [line for line in collision_messages(stack) if "S/alpha-Errors/Resource" in line]
    assert len(found) == 1
    assert "S/Default" in found[0] and "S/Extra" in found[0]
    assert found[0].count("reports S/alpha-Errors/Resource") == 1
    assert "LambdaObservability S/Default with construct_path" in found[0]


def test_a_plain_construct_at_the_reported_path_is_refused_naming_both_owners():
    from constructs import Construct

    stack = path_stack()
    default_fixture(stack, construct_path=HAND, dashboard=False)
    squatter = Construct(stack, "alpha-Errors")
    Construct(squatter, "Resource")
    text = "\n".join(collision_messages(stack))
    assert "S/alpha-Errors/Resource" in text
    assert "LambdaObservability S/Obs" in text
    assert "the construct S/alpha-Errors/Resource" in text


def test_an_alarm_added_later_with_the_id_of_a_stack_alarm_is_refused():
    stack = path_stack()
    obs = default_fixture(stack, construct_path=HAND, dashboard=False)
    metric = cloudwatch.Metric(namespace="N", metric_name="M")
    cloudwatch.Alarm(stack, "Late", metric=metric, threshold=1, evaluation_periods=1)
    cloudwatch.Alarm(obs, "Late", metric=metric, threshold=1, evaluation_periods=1)
    text = "\n".join(collision_messages(stack))
    assert "S/Late/Resource" in text
    assert "LambdaObservability S/Obs" in text and "S/Late" in text
