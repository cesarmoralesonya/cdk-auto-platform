import pytest
from aws_cdk import aws_apigateway as apigw
from aws_cdk.assertions import Match, Template

from cdk_auto_platform.modules.usage_plan.infrastructure import UsagePlanParams, UsagePlanPug
from tests.usage_plans.support import BASIC, GOLD, build, new_stack, resources


def _api_and_stage(stack):
    api = apigw.RestApi(stack, "Plain", deploy=True, cloud_watch_role=False)
    api.root.add_method("GET")
    return api, api.deployment_stage


# Requirement: A plan needs its numbers
def test_a_plan_without_a_stage_raises_and_names_the_argument():
    stack = new_stack()
    api, _ = _api_and_stage(stack)
    with pytest.raises(ValueError, match="stage"):
        UsagePlanParams(api=api, stage=None, tier=GOLD)


def test_a_plan_without_an_api_raises_and_names_the_argument():
    stack = new_stack()
    _, stage = _api_and_stage(stack)
    with pytest.raises(ValueError, match="api"):
        UsagePlanParams(api=None, stage=stage, tier=GOLD)


def test_a_plan_without_a_tier_raises_and_names_the_argument():
    stack = new_stack()
    api, stage = _api_and_stage(stack)
    with pytest.raises(ValueError, match="tier"):
        UsagePlanParams(api=api, stage=stage, tier=None)


def test_a_complete_plan_is_attached_to_the_stage_in_the_same_stack():
    stack = new_stack()
    api, stage = _api_and_stage(stack)
    UsagePlanPug(stack, UsagePlanParams(api=api, stage=stage, tier=GOLD))
    Template.from_stack(stack).has_resource_properties(
        "AWS::ApiGateway::UsagePlan",
        {
            "UsagePlanName": "gold",
            "ApiStages": [{"ApiId": Match.any_value(), "Stage": Match.any_value()}],
            "Throttle": {"RateLimit": 50, "BurstLimit": 100},
            "Quota": {"Limit": 100000, "Period": "MONTH"},
        },
    )


def test_a_stage_from_another_stack_is_refused_because_a_plan_cannot_follow_a_deleted_stage():
    here, there = new_stack(), new_stack()
    api, stage = _api_and_stage(there)
    with pytest.raises(ValueError, match="same stack"):
        UsagePlanPug(here, UsagePlanParams(api=api, stage=stage, tier=GOLD))


def test_a_stage_that_does_not_belong_to_the_api_is_refused():
    stack = new_stack()
    api, _ = _api_and_stage(stack)
    second = apigw.RestApi(stack, "Second", deploy=True, cloud_watch_role=False)
    second.root.add_method("GET")
    with pytest.raises(ValueError, match="stage"):
        UsagePlanPug(stack, UsagePlanParams(api=api, stage=second.deployment_stage, tier=GOLD))


def test_the_plan_logical_id_can_be_kept():
    stack = new_stack()
    api, stage = _api_and_stage(stack)
    UsagePlanPug(stack, UsagePlanParams(api=api, stage=stage, tier=GOLD, logical_id="KeepMe"))
    assert "KeepMe" in Template.from_stack(stack).find_resources("AWS::ApiGateway::UsagePlan")


@pytest.mark.parametrize("bad", ["", "has space", "a-b", 5])
def test_a_logical_id_that_is_not_alphanumeric_raises(bad):
    stack = new_stack()
    api, stage = _api_and_stage(stack)
    with pytest.raises(ValueError, match="logical_id"):
        UsagePlanParams(api=api, stage=stage, tier=GOLD, logical_id=bad)


def test_the_package_builds_one_plan_per_tier_on_the_stage_of_its_api():
    built = build(tiers=(GOLD, BASIC))
    plans = resources(built, "AWS::ApiGateway::UsagePlan")
    assert sorted(p["Properties"]["UsagePlanName"] for p in plans.values()) == ["basic", "gold"]
    assert set(built.plans.plans) == {"gold", "basic"}
    for plan in plans.values():
        (attached,) = plan["Properties"]["ApiStages"]
        assert attached["Stage"] == {"Ref": next(k for k in resources(built, "AWS::ApiGateway::Stage"))}
