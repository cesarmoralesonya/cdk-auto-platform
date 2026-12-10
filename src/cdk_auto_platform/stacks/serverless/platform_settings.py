from dataclasses import dataclass
from typing import Callable, Mapping, Optional, Sequence

from aws_cdk import Stack
from aws_cdk import aws_lambda as lambda_

from cdk_auto_platform.models.auth import PlanTier, Throttle
from cdk_auto_platform.models.stacks.serverless_architecture import ArchitectureStyle
from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from cdk_auto_platform.packages.rest_api import ApiAlarms

AuthorizerFunctionFactory = Callable[[Stack], lambda_.IFunction]

_ALWAYS = (
    ServerlessConcern.PERSISTENCE,
    ServerlessConcern.COMPUTE,
    ServerlessConcern.API,
    ServerlessConcern.OBSERVABILITY,
)


def concerns_for(style: ArchitectureStyle) -> tuple:
    """The concerns a style needs: messaging exists only for the event driven one."""
    return _ALWAYS + ((ServerlessConcern.MESSAGING,) if style is ArchitectureStyle.EVENT_DRIVEN else ())


@dataclass(frozen=True)
class ApiOptions:
    """The arguments of RestApiPackage the builder passes through. Nothing has a usable default but the construct ids.

    The logical ids are parameters so adopting the builder keeps the ids a deployed API already has.
    """

    stage_name: Optional[str] = None
    stage_throttle: Optional[Throttle] = None
    allow_origin: Optional[str] = None
    public_commands: Sequence[str] = ()
    public_queries: Sequence[str] = ()
    public_routes: Sequence[str] = ()
    route_throttles: Optional[Mapping[str, Throttle]] = None
    alarms: Optional[ApiAlarms] = None
    api_logical_id: Optional[str] = None
    stage_logical_id: Optional[str] = None
    authorizer_logical_id: Optional[str] = None
    rest_api_name: Optional[str] = None
    construct_id: str = "Rest"
    usage_plans_construct_id: str = "UsagePlans"

    def rest_api_arguments(self) -> dict:
        names = (
            "stage_name",
            "stage_throttle",
            "allow_origin",
            "public_commands",
            "public_queries",
            "public_routes",
            "route_throttles",
            "alarms",
            "api_logical_id",
            "stage_logical_id",
            "authorizer_logical_id",
            "rest_api_name",
        )
        return {name: getattr(self, name) for name in names}


@dataclass(frozen=True)
class AuthWiring:
    """What the declared authentication needs besides the declaration itself. Each field belongs to one mechanism.

    A field the declared mechanism does not use must stay empty: the builder refuses it instead of ignoring it.
    authorizer_function receives the api stack and returns the function that decides; it is built there because a
    function in another stack would need a CloudFormation export, which the layout refuses.
    """

    authorizer_function: Optional[AuthorizerFunctionFactory] = None
    authorizer_name: Optional[str] = None
    cognito_identity_source: Optional[str] = None
    cognito_cache_ttl_seconds: Optional[int] = None
    tiers: Sequence[PlanTier] = ()
