from dataclasses import dataclass
from typing import Any, Mapping, Optional, Tuple

from cdk_auto_platform.models.auth import Throttle
from cdk_auto_platform.packages.rest_api import checks
from cdk_auto_platform.packages.rest_api.alarms import ApiAlarms
from cdk_auto_platform.packages.rest_api.authorization import RouteAuthorization, require_authorization


@dataclass(frozen=True)
class Settings:
    """Every argument of RestApiPackage, validated once before any resource is created."""

    stage_name: str
    stage_throttle: Throttle
    authorization: RouteAuthorization
    allow_origin: str
    public_commands: Tuple[str, ...]
    public_queries: Tuple[str, ...]
    public_routes: Tuple[str, ...]
    route_throttles: Mapping[str, Throttle]
    alarms: Optional[ApiAlarms]
    api_logical_id: Optional[str]
    stage_logical_id: Optional[str]
    authorizer_logical_id: Optional[str]
    rest_api_name: Optional[str]
    invoke_permissions: str


def validate(**raw: Any) -> Settings:
    authorization = require_authorization(raw["authorization"])
    if raw["authorizer_logical_id"] is not None and authorization.authorizer is None:
        raise ValueError("authorizer_logical_id was given but the authorization strategy builds no authorizer; remove it.")
    alarms = raw["alarms"]
    if alarms is not None and not isinstance(alarms, ApiAlarms):
        raise ValueError("alarms must be an ApiAlarms or None.")
    return Settings(
        stage_name=checks.check_stage_name(raw["stage_name"]),
        stage_throttle=checks.check_throttle(raw["stage_throttle"]),
        authorization=authorization,
        allow_origin=checks.check_origin(raw["allow_origin"]),
        public_commands=checks.check_feature_list(raw["public_commands"], "public_commands"),
        public_queries=checks.check_feature_list(raw["public_queries"], "public_queries"),
        public_routes=checks.check_route_list(raw["public_routes"], "public_routes"),
        route_throttles=_route_throttles(raw["route_throttles"]),
        alarms=alarms,
        api_logical_id=checks.check_logical_id(raw["api_logical_id"], "api_logical_id"),
        stage_logical_id=checks.check_logical_id(raw["stage_logical_id"], "stage_logical_id"),
        authorizer_logical_id=checks.check_logical_id(raw["authorizer_logical_id"], "authorizer_logical_id"),
        rest_api_name=raw["rest_api_name"],
        invoke_permissions=checks.check_invoke_permissions(raw["invoke_permissions"]),
    )


def _route_throttles(raw: Optional[Mapping[str, Throttle]]) -> Mapping[str, Throttle]:
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ValueError("route_throttles must map 'METHOD /path' to a Throttle.")
    return {checks.check_route(route, "route_throttles"): checks.check_throttle(t, f"route_throttles[{route!r}]") for route, t in raw.items()}
