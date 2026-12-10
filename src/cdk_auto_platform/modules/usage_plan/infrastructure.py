import re
from dataclasses import dataclass
from typing import Any, Optional

from aws_cdk import Stack
from aws_cdk import aws_apigateway as apigw
from constructs import Construct

from cdk_auto_platform.models.auth import PlanTier
from cdk_auto_platform.models.modules.pug_module import PugModule

_LOGICAL_ID = re.compile(r"^[A-Za-z0-9]{1,255}$")


def _require(value: Any, argument: str, what: str) -> Any:
    if value is None:
        raise ValueError(f"{argument} is required: {what}")
    return value


@dataclass(frozen=True)
class UsagePlanParams:
    """What one plan needs: the API, its stage and the numbers. No default and no place for a key."""

    api: Optional[apigw.IRestApi] = None
    stage: Optional[apigw.IStage] = None
    tier: Optional[PlanTier] = None
    logical_id: Optional[str] = None

    def __post_init__(self) -> None:
        _require(self.api, "api", "the REST API the plan limits")
        _require(self.stage, "stage", "a plan that is not attached to a stage limits nothing")
        if not isinstance(self.tier, PlanTier):
            raise ValueError(f"tier is required and must be a PlanTier(name, rate_limit, burst_limit, quota_limit, quota_period), got {self.tier!r}")
        if self.logical_id is not None and not (isinstance(self.logical_id, str) and _LOGICAL_ID.match(self.logical_id)):
            raise ValueError(f"logical_id must be alphanumeric, 1 to 255 characters, got {self.logical_id!r}")


def _check_placement(scope: Construct, params: UsagePlanParams) -> None:
    if Stack.of(scope) is not Stack.of(params.stage):
        raise ValueError(
            "the usage plan must be built in the same stack as its stage: a plan cannot follow a stage that is deleted or replaced in another stack"
        )
    if getattr(params.stage, "rest_api", None) is not params.api:
        raise ValueError("stage does not belong to api: attach the plan to the stage of the API it limits")


class UsagePlanPug(PugModule[apigw.UsagePlan]):
    """One usage plan attached to the stage of its API. It creates no key: keys are issued at runtime."""

    def __init__(self, scope: Construct, params: UsagePlanParams) -> None:
        if not isinstance(params, UsagePlanParams):
            raise ValueError("params must be a UsagePlanParams")
        _check_placement(scope, params)
        tier = params.tier
        plan = apigw.UsagePlan(
            scope,
            f"Plan{tier.name}",
            name=tier.name,
            api_stages=[apigw.UsagePlanPerApiStage(api=params.api, stage=params.stage)],
            throttle=apigw.ThrottleSettings(rate_limit=tier.rate_limit, burst_limit=tier.burst_limit),
            quota=apigw.QuotaSettings(limit=tier.quota_limit, period=apigw.Period(tier.quota_period.value)),
        )
        if params.logical_id:
            plan.node.default_child.override_logical_id(params.logical_id)
        super().__init__(plan)
