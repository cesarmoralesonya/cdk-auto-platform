from typing import Dict, Optional, Sequence

from aws_cdk import Aspects, Stack
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_iam as iam
from constructs import Construct

from cdk_auto_platform.models.auth import KeySource, PlanTier
from cdk_auto_platform.modules.usage_plan.infrastructure import UsagePlanParams, UsagePlanPug
from cdk_auto_platform.packages.rest_api import RestApiPackage
from cdk_auto_platform.packages.usage_plans import grant
from cdk_auto_platform.packages.usage_plans.access_log import key_usage_log_format
from cdk_auto_platform.packages.usage_plans.guard import MeteredMethodGuard, NoKeyInTemplateGuard
from cdk_auto_platform.packages.usage_plans.metered import MeteredAuthorization


def _strategy(api: Optional[RestApiPackage]) -> MeteredAuthorization:
    if not isinstance(api, RestApiPackage):
        raise ValueError("api is required and must be the RestApiPackage the plans limit")
    if not isinstance(api.authorization, MeteredAuthorization):
        raise ValueError("the RestApiPackage must be built with authorization=MeteredAuthorization(...): a plan is a meter on top of an authenticator")
    return api.authorization


def _tiers(tiers: Sequence[PlanTier]) -> Sequence[PlanTier]:
    if isinstance(tiers, (str, bytes)) or not tiers:
        raise ValueError("tiers is required: at least one PlanTier(name, rate_limit, burst_limit, quota_limit, quota_period)")
    tiers = tuple(tiers)
    if not all(isinstance(t, PlanTier) for t in tiers):
        raise ValueError("every tier must be a PlanTier")
    names = [t.name for t in tiers]
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        raise ValueError(f"duplicate tier name {repeated}")
    return tiers


class UsagePlans(Construct):
    """The usage plans of one REST API: one plan per tier, attached to its stage in the same stack.

    The package creates plans only. It sets the key source of the API, refuses a method of a metered group that does not
    require a key, and refuses a key or a key value in the template. Keys are issued at runtime with the narrow grant.
    A plan is a fairness tool that meters a caller another mechanism authenticated; it is not a security control.
    """

    def __init__(self, scope: Construct, id: str, *, api: Optional[RestApiPackage] = None, tiers: Sequence[PlanTier] = ()):
        strategy = _strategy(api)
        tiers = _tiers(tiers)
        if Stack.of(scope) is not Stack.of(api.api):
            raise ValueError("UsagePlans must be built in the same stack as its API: a plan cannot follow a stage that is deleted in another stack")
        super().__init__(scope, id)
        strategy.claim(self)
        self._api = api
        self.key_source: KeySource = strategy.key_source
        api.api.node.default_child.api_key_source_type = self.key_source.value.upper()
        stage = api.api.deployment_stage
        self.plans: Dict[str, apigw.UsagePlan] = {t.name: UsagePlanPug(self, UsagePlanParams(api=api.api, stage=stage, tier=t)).play() for t in tiers}
        Aspects.of(api).add(MeteredMethodGuard(strategy.auth_spec))
        Aspects.of(Stack.of(self)).add(NoKeyInTemplateGuard(lambda: [p.usage_plan_id for p in self.plans.values()]))

    def grant_manage_keys(self, grantee: Optional[iam.IGrantable]) -> iam.Grant:
        """Allow the grantee to create keys, update keys and attach them to the plans of this API, and nothing else."""
        if grantee is None:
            raise ValueError("grantee is required: the role or function that issues keys at runtime")
        return grant.manage_keys(self, grantee, [p.usage_plan_id for p in self.plans.values()])

    def log_key_usage(self, destination: Optional[apigw.IAccessLogDestination]) -> None:
        """Write an access log line with the key id to the destination, on the stage of this API."""
        if destination is None:
            raise ValueError("destination is required: an access log destination such as LogGroupLogDestination(log_group)")
        stage = self._api.api.deployment_stage
        stage.node.default_child.access_log_setting = apigw.CfnStage.AccessLogSettingProperty(
            destination_arn=destination.bind(stage).destination_arn, format=key_usage_log_format().to_string()
        )
