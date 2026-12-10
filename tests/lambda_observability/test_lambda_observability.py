"""Synthesised output of LambdaObservability."""

from pathlib import Path

import pytest
from aws_cdk import App, Duration, Stack
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Match, Template

from cdk_auto_platform.packages.lambda_observability import observability as module
from cdk_auto_platform.packages.lambda_observability.observability import LambdaObservability


def _fn(scope, cid, name=None, timeout=30, tracing=None):
    return lambda_.Function(
        scope,
        cid,
        function_name=name or cid,
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c): return 1"),
        timeout=Duration.seconds(timeout),
        tracing=tracing,
    )


@pytest.fixture
def two(stack):
    return [_fn(stack, "alpha"), _fn(stack, "beta", timeout=10)]


def test_three_alarms_per_function_and_one_dashboard(stack, two):
    LambdaObservability(stack, "Obs", functions=two)
    t = Template.from_stack(stack)
    t.resource_count_is("AWS::CloudWatch::Alarm", 6)
    t.resource_count_is("AWS::CloudWatch::Dashboard", 1)
    alarms = t.find_resources("AWS::CloudWatch::Alarm")
    names = sorted(a["Properties"]["MetricName"] for a in alarms.values())
    assert names == ["Duration", "Duration", "Errors", "Errors", "Throttles", "Throttles"]


def test_missing_data_is_not_breaching(stack, two):
    LambdaObservability(stack, "Obs", functions=two)
    Template.from_stack(stack).all_resources_properties(
        "AWS::CloudWatch::Alarm", Match.object_like({"TreatMissingData": "notBreaching"})
    )


def test_duration_threshold_is_a_ratio_of_the_timeout(stack, two):
    LambdaObservability(stack, "Obs", functions=two, duration_ratio=0.5)
    t = Template.from_stack(stack)
    t.has_resource_properties(
        "AWS::CloudWatch::Alarm",
        {"MetricName": "Duration", "Threshold": 15000, "AlarmDescription": "Duration for the Lambda function alpha"},
    )
    t.has_resource_properties(
        "AWS::CloudWatch::Alarm",
        {"MetricName": "Duration", "Threshold": 5000, "AlarmDescription": "Duration for the Lambda function beta"},
    )


def test_thresholds_are_parameters(stack, two):
    LambdaObservability(stack, "Obs", functions=two, errors_threshold=5, throttles_threshold=3, period=Duration.minutes(1))
    t = Template.from_stack(stack)
    t.has_resource_properties("AWS::CloudWatch::Alarm", {"MetricName": "Errors", "Threshold": 5, "Period": 60})
    t.has_resource_properties("AWS::CloudWatch::Alarm", {"MetricName": "Throttles", "Threshold": 3})


def test_empty_list_raises_and_says_nothing_to_monitor(stack):
    with pytest.raises(ValueError, match="nothing to monitor"):
        LambdaObservability(stack, "Obs", functions=[])


def test_duplicate_names_raise_and_name_the_duplicate(stack):
    fns = [_fn(stack, "one", name="same"), _fn(stack, "two", name="same")]
    with pytest.raises(ValueError, match="same"):
        LambdaObservability(stack, "Obs", functions=fns)


@pytest.mark.parametrize(
    "kwargs",
    [{"duration_ratio": 0}, {"duration_ratio": 1.5}, {"errors_threshold": 0}, {"throttles_threshold": -1}],
)
def test_invalid_thresholds_raise(stack, two, kwargs):
    with pytest.raises(ValueError):
        LambdaObservability(stack, "Obs", functions=two, **kwargs)


def test_imported_function_without_timeout_raises(stack):
    imported = lambda_.Function.from_function_name(stack, "Imp", "imported")
    with pytest.raises(ValueError, match="timeout"):
        LambdaObservability(stack, "Obs", functions=[imported])


def test_imported_function_with_timeout_is_covered(stack):
    imported = lambda_.Function.from_function_name(stack, "Imp", "imported")
    LambdaObservability(stack, "Obs", functions=[imported], timeouts={"Imp": Duration.seconds(20)})
    Template.from_stack(stack).has_resource_properties(
        "AWS::CloudWatch::Alarm", {"MetricName": "Duration", "Threshold": 16000}
    )


def test_no_alarm_action_by_default(stack, two):
    LambdaObservability(stack, "Obs", functions=two)
    Template.from_stack(stack).all_resources_properties(
        "AWS::CloudWatch::Alarm", Match.not_(Match.object_like({"AlarmActions": Match.any_value()}))
    )


def test_alarm_action_is_wired_when_given(stack, two):
    topic = sns.Topic(stack, "Topic")
    LambdaObservability(stack, "Obs", functions=two, alarm_topic=topic)
    t = Template.from_stack(stack)
    alarms = t.find_resources("AWS::CloudWatch::Alarm")
    assert len(alarms) == 6
    assert all(a["Properties"]["AlarmActions"] for a in alarms.values())


def test_tracing_is_left_alone():
    def synth(observe):
        s = Stack(App(), "S")
        fns = [_fn(s, "alpha", tracing=lambda_.Tracing.ACTIVE), _fn(s, "beta")]
        if observe:
            LambdaObservability(s, "Obs", functions=fns)
        return Template.from_stack(s).find_resources("AWS::Lambda::Function")

    before, after = synth(False), synth(True)
    assert before == after
    assert any(r["Properties"].get("TracingConfig") == {"Mode": "Active"} for r in after.values())
    assert sum("TracingConfig" in r["Properties"] for r in after.values()) == 1


def test_package_carries_no_product_string():
    banned = ("iden-q", "idenq", "xtellaris", "lambdapug", "ltzvf")
    for path in Path(module.__file__).parent.rglob("*.py"):
        text = path.read_text().lower()
        for word in banned:
            assert word not in text, f"{word} found in {path.name}"


def test_an_override_on_a_function_that_exposes_its_timeout_raises(stack, two):
    with pytest.raises(ValueError, match="exposes its own timeout"):
        LambdaObservability(stack, "Obs", functions=two, timeouts={"beta": Duration.seconds(1)})


def test_a_timeouts_key_naming_no_listed_function_raises(stack, two):
    with pytest.raises(ValueError, match="typo"):
        LambdaObservability(stack, "Obs", functions=two, timeouts={"typo": Duration.seconds(1)})
