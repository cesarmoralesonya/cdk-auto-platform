"""Options of LambdaObservability: alarm kinds, construct ids and the alarm name function."""

import json

import pytest
from aws_cdk import App, Duration, Stack
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Template

from cdk_auto_platform.packages.lambda_observability.observability import LambdaObservability
from tests.helpers import assert_matches_snapshot

VALID = ["Errors", "Throttles", "Duration"]


def _fn(scope, cid, timeout=30):
    return lambda_.Function(
        scope,
        cid,
        function_name=cid,
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c): return 1"),
        timeout=Duration.seconds(timeout),
    )


def _fixture(**options):
    stack = Stack(App(), "S")
    fns = [_fn(stack, "alpha"), _fn(stack, "beta", timeout=10)]
    LambdaObservability(stack, "Obs", functions=fns, alarm_topic=sns.Topic(stack, "Topic"), **options)
    return stack


def _alarms(stack):
    return Template.from_stack(stack).find_resources("AWS::CloudWatch::Alarm")


# Requirement: Defaults keep the published output


def test_default_template_equals_the_2_4_0_template():
    assert_matches_snapshot(Template.from_stack(_fixture()).to_json(), "lambda_observability_2_4_0")


def test_explicit_defaults_equal_the_2_4_0_template():
    explicit = _fixture(alarm_kinds=VALID, alarm_ids=None, alarm_name=None)
    assert_matches_snapshot(Template.from_stack(explicit).to_json(), "lambda_observability_2_4_0")


def test_the_snapshot_is_the_whole_template_not_a_summary():
    template = Template.from_stack(_fixture()).to_json()
    assert len(template["Resources"]) > 6
    assert json.dumps(template, sort_keys=True)


# Requirement: Alarm kinds are chosen explicitly


def test_subset_has_no_duration_alarm():
    stack = _fixture(alarm_kinds=["Errors", "Throttles"])
    names = sorted(a["Properties"]["MetricName"] for a in _alarms(stack).values())
    assert names == ["Errors", "Errors", "Throttles", "Throttles"]


def test_a_single_kind_is_enough():
    stack = _fixture(alarm_kinds=["Errors"])
    assert {a["Properties"]["MetricName"] for a in _alarms(stack).values()} == {"Errors"}


def test_the_order_given_does_not_change_the_template():
    forward = Template.from_stack(_fixture(alarm_kinds=["Errors", "Throttles"])).to_json()
    backward = Template.from_stack(_fixture(alarm_kinds=["Throttles", "Errors"])).to_json()
    assert forward == backward


def test_the_alarms_attribute_holds_only_the_requested_kinds():
    stack = Stack(App(), "S")
    obs = LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_kinds=["Throttles"])
    assert len(obs.alarms["alpha"]) == 1


@pytest.mark.parametrize("empty", [[], (), set()])
def test_empty_list_raises_and_says_at_least_one_kind_is_required(empty):
    with pytest.raises(ValueError, match="(?i)at least one alarm kind is required"):
        _fixture(alarm_kinds=empty)


def test_unknown_kind_raises_and_lists_the_valid_kinds():
    with pytest.raises(ValueError) as caught:
        _fixture(alarm_kinds=["Errors", "latency"])
    message = str(caught.value)
    assert "latency" in message
    for kind in VALID:
        assert kind in message


def test_kinds_are_case_sensitive():
    with pytest.raises(ValueError, match="errors"):
        _fixture(alarm_kinds=["errors"])


def test_a_bare_string_is_refused_instead_of_read_as_letters():
    with pytest.raises(ValueError, match="list of kinds"):
        _fixture(alarm_kinds="Errors")


def test_a_repeated_kind_raises():
    with pytest.raises(ValueError, match="more than once"):
        _fixture(alarm_kinds=["Errors", "Errors"])


def test_duration_not_requested_does_not_need_a_timeout():
    stack = Stack(App(), "S")
    imported = lambda_.Function.from_function_name(stack, "Imp", "imported")
    LambdaObservability(stack, "Obs", functions=[imported], alarm_kinds=["Errors", "Throttles"])
    assert len(_alarms(stack)) == 2


def test_duration_requested_still_needs_a_timeout():
    stack = Stack(App(), "S")
    imported = lambda_.Function.from_function_name(stack, "Imp", "imported")
    with pytest.raises(ValueError, match="timeout"):
        LambdaObservability(stack, "Obs", functions=[imported], alarm_kinds=["Duration"])


# Requirement: Ids and names can reproduce a deployed set


def test_reproduced_names_and_ids():
    stack = _fixture(
        alarm_kinds=["Errors", "Throttles"],
        alarm_ids={"Errors": lambda key: f"{key}-errors", "Throttles": lambda key: f"{key}-throttled"},
        alarm_name=lambda key, kind: f"{key}-{'throttled' if kind == 'Throttles' else 'errors'}",
    )
    template = Template.from_stack(stack)
    names = sorted(a["Properties"]["AlarmName"] for a in template.find_resources("AWS::CloudWatch::Alarm").values())
    assert names == ["alpha-errors", "alpha-throttled", "beta-errors", "beta-throttled"]
    logical = sorted(template.find_resources("AWS::CloudWatch::Alarm"))
    assert any(i.startswith("Obsalphaerrors") for i in logical)
    assert any(i.startswith("Obsalphathrottled") for i in logical)


def test_a_deployed_logical_id_can_be_pinned_through_the_alarms_attribute():
    """The logical id carries the path of the parent construct, so a deployed id is pinned from the caller."""
    stack = Stack(App(), "S")
    obs = LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_kinds=["Errors"])
    obs.alarms["alpha"][0].node.default_child.override_logical_id("alphaerrors76A282AC")
    assert "alphaerrors76A282AC" in Template.from_stack(stack).find_resources("AWS::CloudWatch::Alarm")


def test_a_string_id_is_a_suffix_after_the_function_name():
    stack = Stack(App(), "S")
    obs = LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_ids={"Throttles": "throttled"})
    ids = sorted(child.node.id for child in obs.node.children)
    assert "alpha-throttled" in ids and "alpha-Errors" in ids and "alpha-Duration" in ids


def test_an_id_for_a_kind_not_requested_raises():
    with pytest.raises(ValueError, match="Duration"):
        _fixture(alarm_kinds=["Errors"], alarm_ids={"Duration": "d"})


def test_an_id_for_an_unknown_kind_raises_and_lists_the_valid_kinds():
    with pytest.raises(ValueError, match="Throttles"):
        _fixture(alarm_ids={"latency": "l"})


@pytest.mark.parametrize("bad", ["", "   ", None, 3])
def test_a_bad_construct_id_raises(bad):
    with pytest.raises(ValueError, match="construct id"):
        _fixture(alarm_ids={"Errors": lambda key: bad})


def test_two_alarms_with_the_same_construct_id_raise_naming_both():
    with pytest.raises(ValueError) as caught:
        _fixture(alarm_kinds=["Errors", "Throttles"], alarm_ids={"Errors": lambda k: f"{k}-x", "Throttles": lambda k: f"{k}-x"})
    assert "alpha-x" in str(caught.value)
    assert "Errors" in str(caught.value) and "Throttles" in str(caught.value)


def test_a_custom_id_cannot_collide_with_the_dashboard():
    with pytest.raises(ValueError, match="Dashboard"):
        _fixture(alarm_kinds=["Errors"], alarm_ids={"Errors": lambda key: "Dashboard"})


def test_no_name_function_leaves_the_alarm_unnamed():
    assert all("AlarmName" not in a["Properties"] for a in _alarms(_fixture()).values())


@pytest.mark.parametrize("bad", ["", "   ", "\t\n"])
def test_a_blank_name_raises(bad):
    with pytest.raises(ValueError, match="blank"):
        _fixture(alarm_name=lambda key, kind: bad)


def test_a_name_over_the_cloudwatch_limit_raises():
    with pytest.raises(ValueError, match="255"):
        _fixture(alarm_name=lambda key, kind: "a" * 256)


def test_a_name_of_exactly_255_characters_is_accepted():
    stack = _fixture(alarm_kinds=["Errors"], alarm_name=lambda key, kind: key.ljust(255, "x"))
    assert all(len(a["Properties"]["AlarmName"]) == 255 for a in _alarms(stack).values())


@pytest.mark.parametrize("bad", [None, 7, b"x"])
def test_a_name_that_is_not_a_string_raises(bad):
    with pytest.raises(ValueError, match="string"):
        _fixture(alarm_name=lambda key, kind: bad)


def test_a_name_collision_raises_naming_both_alarms():
    with pytest.raises(ValueError) as caught:
        _fixture(alarm_name=lambda key, kind: "same")
    message = str(caught.value)
    assert "same" in message
    assert "alpha" in message and "Errors" in message and "Throttles" in message


def test_the_name_function_receives_the_function_name_and_the_kind():
    seen = []
    _fixture(alarm_name=lambda key, kind: seen.append((key, kind)) or f"{key}-{kind}")
    assert ("alpha", "Errors") in seen and ("beta", "Duration") in seen
    assert len(seen) == 6


def test_a_name_function_that_is_not_callable_raises():
    with pytest.raises(ValueError, match="callable"):
        _fixture(alarm_name="fixed")


def test_the_options_do_not_touch_thresholds_or_actions():
    default = _alarms(_fixture())
    named = _alarms(_fixture(alarm_name=lambda key, kind: f"{key}-{kind}"))
    strip = lambda alarms: sorted(  # noqa: E731
        json.dumps({k: v for k, v in a["Properties"].items() if k != "AlarmName"}, sort_keys=True) for a in alarms.values()
    )
    assert strip(default) == strip(named)


# Documentation


def test_the_document_names_every_option_and_its_default():
    from pathlib import Path

    text = (Path(__file__).parents[2] / "docs" / "lambda-observability.md").read_text()
    for option in ("alarm_kinds", "alarm_ids", "alarm_name"):
        assert f"`{option}`" in text
    for default in ("`Errors`, `Throttles`, `Duration`", "`{function name}-{kind}`", "none (CloudFormation generates the name)"):
        assert default in text
    for kind in VALID:
        assert kind in text
