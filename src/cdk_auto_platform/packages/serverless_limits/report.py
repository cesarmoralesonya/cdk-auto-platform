from datetime import date
from typing import Optional

from aws_cdk import Annotations
from constructs import IConstruct

from cdk_auto_platform.models.limits.serverless_limits import (
    SERVERLESS_LIMIT_CONSTANTS,
    STALE_AFTER_DAYS,
    ServerlessAssumptions,
    constant,
    container_cost_per_month,
    crossover_million_requests,
    identity_cost_per_month,
    request_cost_per_million,
    stale_constants,
)

DOC = "docs/serverless-limits.md"


def _usd(value: float) -> str:
    return f"${value:,.2f}" if value < 100 and value != round(value) else f"${value:,.0f}"


def _limit(name: str) -> str:
    return f"{constant(name).value:,}"


def _carried(*names: str) -> str:
    return " (carried over, not re-read)" if any(not constant(n).verified for n in names) else ""


def _read_label() -> str:
    verified = [c.read_on for c in SERVERLESS_LIMIT_CONSTANTS if c.verified]
    carried = sorted(c.name for c in SERVERLESS_LIMIT_CONSTANTS if not c.verified)
    label = f"constants re-read {min(verified).isoformat()}"
    return label + (f", carried over and not re-read: {', '.join(carried)}" if carried else "")


def build_report(assumptions: ServerlessAssumptions) -> str:
    a = assumptions
    tier = a.identity_tier
    free = "no free allowance" if tier == "plus" else f"{_limit('cognito_essentials_free_mau')} free"
    monthly_requests = a.requests_per_month
    request_month = request_cost_per_million(a) * monthly_requests / 1_000_000
    return (
        f"Serverless limits, {_read_label()}. "
        f"Assumptions are not measurements. "
        f"Request path: {_usd(request_cost_per_million(a))} per million requests "
        f"(assumed: command {a.command_ms} ms at {a.command_memory_mb} MB, authorizer {a.authorizer_ms} ms at "
        f"{a.authorizer_memory_mb} MB with no cache, one DynamoDB read and one write), "
        f"{_usd(request_month)} per month at {monthly_requests:,} requests "
        f"(assumed: {a.requests_per_user_per_month} requests per user per month). "
        f"Identity: {_usd(identity_cost_per_month(a))} per month at {a.monthly_active_users:,} monthly active users "
        f"(assumed: Cognito {tier}, {free}). "
        f"Crossover: about {crossover_million_requests(a):,.0f} million requests per month, above which "
        f"{a.container_tasks} Fargate tasks of {a.container_vcpu:g} vCPU and {a.container_memory_gb:g} GB at "
        f"{_usd(container_cost_per_month(a))} per month are cheaper on compute alone "
        f"(assumed: no load balancer, one task serves the load, to be measured){_carried('fargate_price_per_vcpu_hour_x86', 'fargate_price_per_gb_hour_x86')}. "
        f"Account limits per Region: API Gateway REST {_limit('apigw_rest_throttle_rate_default')} requests per "
        f"second steady and {_limit('apigw_rest_throttle_burst_default')} burst "
        f"({_limit('apigw_rest_throttle_rate_new_region')} and {_limit('apigw_rest_throttle_burst_new_region')} "
        f"in some newer Regions), payload {_limit('apigw_payload_max')} MB, "
        f"{_limit('apigw_api_keys_per_region')} API keys, {_limit('apigw_usage_plans_per_region')} usage plans, "
        f"authorizer cache at most {_limit('apigw_authorizer_cache_ttl_max')} s{_carried('apigw_authorizer_cache_ttl_max')}, "
        f"Lambda {_limit('lambda_concurrency_default')} concurrent executions. "
        f"Method and refresh: {DOC}."
    )


def report_serverless_limits(
    scope: IConstruct,
    assumptions: Optional[ServerlessAssumptions] = None,
    today: Optional[date] = None,
) -> None:
    """Print the serverless price and scale limits at synth as annotations. The template does not change.

    One information annotation carries the figures with their assumptions. One warning per constant read more than
    STALE_AFTER_DAYS before `today` names the constant, the date it was read and its source: a stale price is a wrong
    answer, and `cdk synth --strict` turns the warning into a failure.
    """
    assumptions = assumptions or ServerlessAssumptions()
    today = today or date.today()
    annotations = Annotations.of(scope)
    annotations.add_info(build_report(assumptions))
    for c in stale_constants(today):
        age = (today - c.read_on).days
        annotations.add_warning(
            f"Stale serverless constant {c.name}: read {c.read_on.isoformat()} ({age} days ago, the limit is "
            f"{STALE_AFTER_DAYS}); re-read {c.source_url} and update models/limits/serverless_limits.py."
        )
