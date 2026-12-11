"""Fixture of task 1.2: the declared profile of 02-nonfunctional.md (command 150 ms at 2048 MB, authorizer 20 ms at 256 MB
with cache 0, concurrency budget 800, peak 1,000 requests per second, 1,000,000 users at 100 requests each).

Every figure here is an assumption of that document, not a measurement. The library carries none of them as a default.
"""
from dataclasses import replace
from datetime import date

from cdk_auto_platform.models.limits.serverless_limits import READ_ON
from cdk_auto_platform.models.limits.serverless_workload import (
    AuthorizerProfile,
    FunctionProfile,
    Mechanism,
    ServerlessWorkload,
)

TODAY = READ_ON  # the constants are fresh on the day they were read

REFERENCE_PROFILE = dict(
    users=1_000_000,
    requests_per_user_per_month=100,
    peak_requests_per_second=1_000,
    burst_requests_per_second=1_000,
    command=FunctionProfile(duration_ms=150, memory_mb=2048),
    authorizer=AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=0),
    mechanism=Mechanism.CUSTOM_AUTHORIZER,
    concurrency_budget=800,
)


def workload(**changes) -> ServerlessWorkload:
    return ServerlessWorkload(**{**REFERENCE_PROFILE, **changes})


def with_authorizer(**changes) -> AuthorizerProfile:
    return replace(REFERENCE_PROFILE["authorizer"], **changes)


__all__ = ["REFERENCE_PROFILE", "TODAY", "workload", "with_authorizer", "date"]
