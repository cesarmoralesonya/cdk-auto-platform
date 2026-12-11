"""Output parity options of LambdaObservability: description text, optional dashboard and a reasoned no-alarms mode."""

from pathlib import Path

import pytest
from aws_cdk import App, Duration, Stack, Tags
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk.assertions import Annotations, Match, Template

from cdk_auto_platform.packages.lambda_observability.observability import LambdaObservability
from tests.helpers import assert_matches_snapshot

REGION_ACCOUNT = "arn:aws:lambda:eu-west-1:111122223333:function:"
PRODUCT_FUNCTIONS = ["tx-prod-auth-commands", "tx-prod-auth-queries", "tx-prod-poller"]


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


def _tree_alarms(stack):
    return [c for c in stack.node.find_all() if isinstance(c, cloudwatch.Alarm)]


def _short(name):
    return name.replace("tx-prod-", "")


def _product_description(name, kind):
    return f"{'Errors' if kind == 'Errors' else 'Throttles'} alarm for {name}"


def _product_alarm_name(name, kind):
    return f"{name}-{'errors' if kind == 'Errors' else 'throttled'}"


def _imported(stack, name):
    return lambda_.Function.from_function_arn(stack, f"imp-{name}", f"{REGION_ACCOUNT}{name}")


def _product_stack(use_library, tags=True):
    """The measured product shape: literal ARN imports, construct id Default, no dashboard, own dashboard and alarms."""
    stack = Stack(App(), "ObservabilityStack")
    topic = sns.Topic(stack, "AlarmTopic")
    fns = [_imported(stack, n) for n in PRODUCT_FUNCTIONS]
    if use_library:
        LambdaObservability(
            stack,
            "Default",
            functions=fns,
            alarm_kinds=["Errors", "Throttles"],
            alarm_ids={
                "Errors": lambda n: f"{_short(n)}-errors",
                "Throttles": lambda n: f"{_short(n)}-throttled",
            },
            alarm_name=_product_alarm_name,
            alarm_description=_product_description,
            alarm_topic=topic,
            dashboard=False,
        )
    else:
        action = cw_actions.SnsAction(topic)
        for fn, name in zip(fns, PRODUCT_FUNCTIONS):
            for kind, suffix, metric in (
                ("Errors", "errors", fn.metric_errors(period=Duration.minutes(5), statistic="Sum")),
                ("Throttles", "throttled", fn.metric_throttles(period=Duration.minutes(5), statistic="Sum")),
            ):
                alarm = cloudwatch.Alarm(
                    stack,
                    f"{_short(name)}-{suffix}",
                    alarm_name=_product_alarm_name(name, kind),
                    metric=metric,
                    threshold=1,
                    evaluation_periods=1,
                    comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                    treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
                    alarm_description=_product_description(name, kind),
                )
                alarm.add_alarm_action(action)
    # Product code, identical in both stacks: its own dashboard and three non function alarms.
    cloudwatch.Dashboard(stack, "dashboard", dashboard_name="tx-prod-dashboard")
    for extra in ("api-5xx", "passphrase-spray", "api-latency"):
        cloudwatch.Alarm(
            stack,
            extra,
            alarm_name=extra,
            metric=cloudwatch.Metric(namespace="Product", metric_name=extra),
            threshold=1,
            evaluation_periods=1,
        )
    if tags:
        Tags.of(stack).add("env", "prod")
    return stack


# Requirement: Defaults keep the 2.5.0 output


def test_default_template_equals_the_2_5_0_template():
    assert_matches_snapshot(Template.from_stack(_fixture()).to_json(), "lambda_observability_2_4_0")


def test_options_at_their_default_values_change_nothing():
    explicit = _fixture(dashboard=True, alarm_description=None, no_alarms_reason=None)
    assert_matches_snapshot(Template.from_stack(explicit).to_json(), "lambda_observability_2_4_0")


def test_default_description_is_the_library_text():
    descriptions = {a["Properties"]["AlarmDescription"] for a in _alarms(_fixture()).values()}
    assert "Errors for the Lambda function alpha" in descriptions
    assert "Duration for the Lambda function beta" in descriptions


# Requirement: The alarm description can be supplied


def test_description_callable_gives_the_product_text():
    stack = _fixture(alarm_description=lambda name, kind: f"{kind} alarm for {name}")
    descriptions = sorted(a["Properties"]["AlarmDescription"] for a in _alarms(stack).values())
    assert "Errors alarm for alpha" in descriptions
    assert "Throttles alarm for beta" in descriptions
    assert len(descriptions) == 6


def test_description_callable_receives_the_function_name_then_the_kind():
    calls = []
    _fixture(alarm_description=lambda name, kind: calls.append((name, kind)) or "x")
    assert ("alpha", "Errors") in calls and ("beta", "Duration") in calls


def test_descriptions_may_repeat():
    stack = _fixture(alarm_description=lambda name, kind: "same")
    assert {a["Properties"]["AlarmDescription"] for a in _alarms(stack).values()} == {"same"}


def test_only_the_description_changes():
    default = Template.from_stack(_fixture()).to_json()
    custom = Template.from_stack(_fixture(alarm_description=lambda n, k: "x")).to_json()
    for template in (default, custom):
        for resource in template["Resources"].values():
            if resource["Type"] == "AWS::CloudWatch::Alarm":
                resource["Properties"].pop("AlarmDescription")
    assert default == custom


@pytest.mark.parametrize("bad", ["", "   ", "\n"])
def test_a_blank_description_raises_and_leaves_no_alarm(bad):
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match=r"alpha.*Errors|Errors.*alpha") as err:
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_description=lambda n, k: bad)
    assert "blank" in str(err.value) and "1024" in str(err.value)
    assert _tree_alarms(stack) == []
    assert stack.node.try_find_child("Obs") is not None and not [
        c for c in stack.node.find_child("Obs").node.children if isinstance(c, cloudwatch.Alarm)
    ]


def test_a_description_over_1024_characters_raises_and_leaves_no_alarm():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="1025") as err:
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_description=lambda n, k: "x" * 1025)
    assert "1024" in str(err.value) and "alpha" in str(err.value)
    assert _tree_alarms(stack) == []


def test_a_description_of_exactly_1024_characters_is_accepted():
    stack = _fixture(alarm_description=lambda n, k: "x" * 1024)
    assert len(next(iter(_alarms(stack).values()))["Properties"]["AlarmDescription"]) == 1024


@pytest.mark.parametrize("bad", [None, 3, b"x", ["x"]])
def test_a_description_that_is_not_a_string_raises(bad):
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="must be a string"):
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_description=lambda n, k: bad)
    assert _tree_alarms(stack) == []


def test_a_description_that_is_not_callable_raises_and_says_what_is_needed():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match=r"callable.*function name.*kind"):
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_description="text")


# Requirement: The dashboard can be left to the product


def test_dashboard_false_creates_no_dashboard_and_keeps_the_alarms():
    default = _alarms(_fixture())
    stack = _fixture(dashboard=False)
    template = Template.from_stack(stack)
    template.resource_count_is("AWS::CloudWatch::Dashboard", 0)
    assert _alarms(stack) == default


def test_dashboard_attribute_is_none_with_false_and_a_dashboard_by_default():
    stack = Stack(App(), "S")
    off = LambdaObservability(stack, "Off", functions=[_fn(stack, "alpha")], dashboard=False)
    on = LambdaObservability(stack, "On", functions=[_fn(stack, "beta")])
    assert off.dashboard is None
    assert isinstance(on.dashboard, cloudwatch.Dashboard)


def test_dashboard_false_with_a_name_raises():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="name needs a dashboard"):
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], dashboard=False, dashboard_name="x")
    assert _tree_alarms(stack) == []


@pytest.mark.parametrize("bad", ["no", 0, 1, None])
def test_a_dashboard_that_is_not_a_boolean_raises(bad):
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="boolean"):
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], dashboard=bad)


def test_the_id_dashboard_is_free_for_an_alarm_when_there_is_no_dashboard():
    stack = Stack(App(), "S")
    LambdaObservability(
        stack,
        "Obs",
        functions=[_fn(stack, "alpha")],
        alarm_kinds=["Errors"],
        alarm_ids={"Errors": lambda n: "Dashboard"},
        dashboard=False,
    )
    assert len(_alarms(stack)) == 1


def test_the_id_dashboard_is_still_reserved_while_the_dashboard_exists():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="Dashboard"):
        LambdaObservability(
            stack,
            "Obs",
            functions=[_fn(stack, "alpha")],
            alarm_kinds=["Errors"],
            alarm_ids={"Errors": lambda n: "Dashboard"},
        )


def test_the_product_dashboard_keeps_its_logical_id():
    def build(with_library):
        stack = Stack(App(), "S")
        if with_library:
            LambdaObservability(
                stack, "Default", functions=[_imported(stack, "tx-a")], alarm_kinds=["Errors"], dashboard=False
            )
        cloudwatch.Dashboard(stack, "dashboard", dashboard_name="product")
        return Template.from_stack(stack).find_resources("AWS::CloudWatch::Dashboard")

    assert list(build(True)) == list(build(False))
    assert list(build(True))[0].startswith("dashboard")


# Requirement: No alarms is an explicit, reasoned mode

REASON = "dev: zero alarms by design, cost decision of 2026-12"


def test_declared_absence_creates_no_alarm_and_maps_each_function_to_an_empty_list():
    stack = Stack(App(), "S")
    obs = LambdaObservability(
        stack, "Obs", functions=[_fn(stack, "alpha"), _fn(stack, "beta")], no_alarms_reason=REASON
    )
    Template.from_stack(stack).resource_count_is("AWS::CloudWatch::Alarm", 0)
    assert obs.alarms == {"alpha": [], "beta": []}
    assert obs.no_alarms_reason == REASON


def test_declared_absence_is_a_warning_in_the_synth_output():
    stack = Stack(App(), "S")
    LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason=REASON)
    found = Annotations.from_stack(stack).find_warning("/S/Obs", Match.string_like_regexp(REASON))
    assert len(found) == 1


def test_declared_absence_is_kept_in_the_construct_metadata():
    stack = Stack(App(), "S")
    obs = LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason=REASON)
    entries = [(m.type, m.data) for m in obs.node.metadata]
    assert ("cdk-auto-platform:no-alarms-reason", REASON) in entries


def test_declared_absence_adds_no_alarm_with_a_default_dashboard_and_needs_no_timeout():
    stack = Stack(App(), "S")
    imported = lambda_.Function.from_function_name(stack, "imported", "imported")
    obs = LambdaObservability(stack, "Obs", functions=[imported], no_alarms_reason=REASON)
    template = Template.from_stack(stack)
    template.resource_count_is("AWS::CloudWatch::Dashboard", 1)
    template.resource_count_is("AWS::CloudWatch::Alarm", 0)
    assert obs.dashboard is not None


def test_declared_absence_may_combine_with_no_dashboard_and_creates_nothing():
    stack = Stack(App(), "S")
    LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason=REASON, dashboard=False)
    template = Template.from_stack(stack).to_json()
    assert not [r for r in template.get("Resources", {}).values() if r["Type"].startswith("AWS::CloudWatch")]


def test_declared_absence_with_dashboard_name_and_dashboard_false_is_refused():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="name needs a dashboard"):
        LambdaObservability(
            stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason=REASON, dashboard=False, dashboard_name="x"
        )


@pytest.mark.parametrize("empty", [[], ()])
def test_empty_kinds_are_still_refused_and_the_message_names_the_option(empty):
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="no_alarms_reason") as err:
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_kinds=empty)
    assert "At least one alarm kind is required" in str(err.value)


@pytest.mark.parametrize("bad", ["", "   ", "\t\n", "x" * 201, 5, b"reason", ["reason"]])
def test_an_invalid_reason_raises_and_says_what_a_valid_one_is(bad):
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="no_alarms_reason") as err:
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason=bad)
    assert "200" in str(err.value)


def test_a_reason_of_exactly_200_characters_is_accepted():
    stack = Stack(App(), "S")
    obs = LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason="x" * 200)
    assert obs.no_alarms_reason == "x" * 200


def test_an_unresolved_token_is_refused_as_a_reason():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="no_alarms_reason") as err:
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason=stack.region)
    assert "literal" in str(err.value)


@pytest.mark.parametrize(
    "option,value",
    [
        ("alarm_kinds", ["Errors"]),
        ("alarm_ids", {"Errors": "e"}),
        ("alarm_name", lambda n, k: "x"),
        ("alarm_description", lambda n, k: "x"),
        ("alarm_topic", "topic"),
    ],
)
def test_the_mode_refuses_every_alarm_option_naming_both(option, value):
    stack = Stack(App(), "S")
    if option == "alarm_topic":
        value = sns.Topic(stack, "Topic")
    with pytest.raises(ValueError, match=option) as err:
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], no_alarms_reason=REASON, **{option: value})
    assert "no_alarms_reason" in str(err.value)
    assert _tree_alarms(stack) == []


def test_an_empty_alarm_kinds_with_a_reason_is_refused_as_a_contradiction():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="alarm_kinds"):
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_kinds=[], no_alarms_reason=REASON)


def test_an_empty_alarm_ids_with_a_reason_is_refused_too():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="alarm_ids"):
        LambdaObservability(stack, "Obs", functions=[_fn(stack, "alpha")], alarm_ids={}, no_alarms_reason=REASON)


def test_functions_are_still_checked_in_the_mode():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="nothing to monitor"):
        LambdaObservability(stack, "Obs", functions=[], no_alarms_reason=REASON)
    with pytest.raises(ValueError, match="Duplicate"):
        LambdaObservability(
            stack, "Obs2", functions=[_fn(stack, "a"), _fn(Stack(App(), "T"), "a")], no_alarms_reason=REASON
        )


def test_the_warning_is_absent_without_the_mode():
    stack = _fixture()
    assert Annotations.from_stack(stack).find_warning("*", Match.any_value()) == []


# Requirement: Adoption caveats are pinned


def test_the_construct_id_default_adds_no_segment_to_the_alarm_logical_id():
    def logical_ids(factory):
        stack = Stack(App(), "S")
        factory(stack)
        return sorted(Template.from_stack(stack).find_resources("AWS::CloudWatch::Alarm"))

    def through_library(stack):
        LambdaObservability(
            stack,
            "Default",
            functions=[_imported(stack, "tx-auth")],
            alarm_kinds=["Errors"],
            alarm_ids={"Errors": lambda n: "tx-auth-errors"},
            dashboard=False,
        )

    def direct(stack):
        cloudwatch.Alarm(
            stack,
            "tx-auth-errors",
            metric=_imported(stack, "tx-auth").metric_errors(),
            threshold=1,
            evaluation_periods=1,
        )

    assert logical_ids(through_library) == logical_ids(direct)


def test_another_construct_id_does_add_a_segment():
    stack = Stack(App(), "S")
    LambdaObservability(stack, "Obs", functions=[_imported(stack, "tx-auth")], alarm_kinds=["Errors"], dashboard=False)
    (logical,) = _alarms(stack)
    assert logical.startswith("Obs")


def test_an_imported_function_by_name_is_keyed_by_its_construct_id():
    stack = Stack(App(), "S")
    imported = lambda_.Function.from_function_name(stack, "fn-a", "real-name")
    obs = LambdaObservability(
        stack,
        "Obs",
        functions=[imported],
        alarm_kinds=["Errors"],
        alarm_name=lambda name, kind: f"{name}-{kind}",
        alarm_description=lambda name, kind: f"{kind} of {name}",
    )
    assert list(obs.alarms) == ["fn-a"]
    (alarm,) = _alarms(stack).values()
    assert alarm["Properties"]["AlarmName"] == "fn-a-Errors"
    assert alarm["Properties"]["AlarmDescription"] == "Errors of fn-a"


def test_an_imported_function_by_literal_arn_has_a_literal_dimension():
    stack = Stack(App(), "S")
    LambdaObservability(
        stack, "Obs", functions=[_imported(stack, "tx-literal")], alarm_kinds=["Errors"], dashboard=False
    )
    (alarm,) = _alarms(stack).values()
    assert alarm["Properties"]["Dimensions"] == [{"Name": "FunctionName", "Value": "tx-literal"}]


# An alarm id that leaves an empty logical id


def test_default_under_default_is_refused_before_any_alarm_exists():
    stack = Stack(App(), "S")
    with pytest.raises(ValueError, match="logical id") as err:
        LambdaObservability(
            stack,
            "Default",
            functions=[_imported(stack, "tx-auth")],
            alarm_kinds=["Errors"],
            alarm_ids={"Errors": lambda n: "Default"},
            dashboard=False,
        )
    assert "Default" in str(err.value)
    assert _tree_alarms(stack) == []


def test_default_alarm_id_is_fine_under_another_construct_id():
    stack = Stack(App(), "S")
    LambdaObservability(
        stack,
        "Obs",
        functions=[_imported(stack, "tx-auth")],
        alarm_kinds=["Errors"],
        alarm_ids={"Errors": lambda n: "Default"},
        dashboard=False,
    )
    assert len(_alarms(stack)) == 1


# Fixture of the measured product shape


def test_fixture_alarms_equal_the_same_alarms_created_directly():
    library = Template.from_stack(_product_stack(True)).find_resources("AWS::CloudWatch::Alarm")
    direct = Template.from_stack(_product_stack(False)).find_resources("AWS::CloudWatch::Alarm")
    assert sorted(library) == sorted(direct)
    # Whole resources: tags, alarm actions, missing data treatment, description, dimensions, thresholds.
    assert library == direct


def test_fixture_has_the_function_alarms_and_the_three_product_alarms_without_a_clash():
    alarms = Template.from_stack(_product_stack(True)).find_resources("AWS::CloudWatch::Alarm")
    names = sorted(a["Properties"]["AlarmName"] for a in alarms.values())
    assert len(names) == len(set(names)) == 2 * len(PRODUCT_FUNCTIONS) + 3
    for extra in ("api-5xx", "passphrase-spray", "api-latency"):
        assert extra in names


def test_fixture_dashboard_keeps_the_product_logical_id():
    library = Template.from_stack(_product_stack(True)).find_resources("AWS::CloudWatch::Dashboard")
    direct = Template.from_stack(_product_stack(False)).find_resources("AWS::CloudWatch::Dashboard")
    assert library == direct and len(library) == 1


def test_fixture_template_equals_the_direct_template_as_a_whole():
    assert Template.from_stack(_product_stack(True)).to_json() == Template.from_stack(_product_stack(False)).to_json()


def test_fixture_alarm_properties_that_must_match_are_the_expected_ones():
    alarms = Template.from_stack(_product_stack(True)).find_resources("AWS::CloudWatch::Alarm")
    one = next(a for a in alarms.values() if a["Properties"]["AlarmName"] == "tx-prod-poller-throttled")
    props = one["Properties"]
    assert props["TreatMissingData"] == "notBreaching"
    assert props["AlarmActions"] and props["AlarmDescription"] == "Throttles alarm for tx-prod-poller"
    assert props["Dimensions"] == [{"Name": "FunctionName", "Value": "tx-prod-poller"}]


# Documentation


def test_the_document_names_every_new_option_and_caveat():
    text = (Path(__file__).parents[2] / "docs" / "lambda-observability.md").read_text()
    for option in ("alarm_description", "dashboard", "no_alarms_reason"):
        assert f"`{option}`" in text
    for phrase in (
        "`Default`",
        "from_function_arn",
        "from_function_name",
        "1024",
        "200 characters",
        "`dashboard=False`",
    ):
        assert phrase in text
    assert chr(0x2014) not in text
