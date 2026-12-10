import re
from typing import Any, Iterable, Optional, Tuple

from cdk_auto_platform.models.auth import Throttle

_FEATURE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_ROUTE = re.compile(r"^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) (/\S*)$")
_ORIGIN_FORBIDDEN = re.compile(r"[\s'\",\\]")


def _matching(value: Any, pattern: "re.Pattern", message: str) -> str:
    if not (isinstance(value, str) and pattern.match(value)):
        raise ValueError(message)
    return value


INVOKE_PERMISSIONS = ("per_route", "per_function")


def check_invoke_permissions(value: Any) -> str:
    if not (isinstance(value, str) and value in INVOKE_PERMISSIONS):
        raise ValueError(f"invoke_permissions must be one of {' or '.join(map(repr, INVOKE_PERMISSIONS))}, not {value!r}.")
    return value


def check_feature(name: Any, what: str = "feature") -> str:
    return _matching(name, _FEATURE, f"{what} {name!r} is not a valid feature name: use letters, digits, '-' and '_' (a single path segment).")


def _as_list(value: Any, argument: str, what: str) -> Tuple[Any, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
        raise ValueError(f"{argument} must be a list of {what}, not {value!r}.")
    return tuple(value)


def check_feature_list(names: Any, argument: str) -> Tuple[str, ...]:
    return tuple(check_feature(n, f"{argument} entry") for n in _as_list(names, argument, "feature names"))


def check_route(route: Any, argument: str) -> str:
    return _matching(route, _ROUTE, f"{argument} entry {route!r} must be written 'METHOD /path' with a concrete method (ANY is not allowed).")


def check_route_list(routes: Any, argument: str) -> Tuple[str, ...]:
    return tuple(check_route(r, argument) for r in _as_list(routes, argument, "'METHOD /path' routes"))


def check_origin(origin: Any) -> str:
    if not isinstance(origin, str) or not origin.strip():
        raise ValueError("allow_origin is required: the single origin the gateway error responses allow, for example 'https://app.example.com'.")
    if _ORIGIN_FORBIDDEN.search(origin):
        raise ValueError(f"allow_origin {origin!r} must hold one origin with no spaces, quotes, commas or backslashes.")
    return origin


def check_stage_name(stage_name: Any) -> str:
    if not (isinstance(stage_name, str) and re.fullmatch(r"[A-Za-z0-9_]{1,128}", stage_name)):
        raise ValueError(f"stage_name is required and must be 1 to 128 letters, digits or '_', got {stage_name!r}.")
    return stage_name


def check_throttle(throttle: Any, argument: str = "stage_throttle") -> Throttle:
    if not isinstance(throttle, Throttle):
        raise ValueError(f"{argument} is required and must be a Throttle(rate_limit, burst_limit); the library has no default.")
    return throttle


def check_logical_id(value: Optional[str], argument: str) -> Optional[str]:
    if value is None:
        return None
    if not (isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9]{1,255}", value)):
        raise ValueError(f"{argument} must be 1 to 255 letters and digits (a CloudFormation logical id), got {value!r}.")
    return value
