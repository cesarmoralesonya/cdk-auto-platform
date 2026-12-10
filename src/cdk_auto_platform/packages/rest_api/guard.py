from typing import AbstractSet, Callable, List

import jsii
from aws_cdk import IAspect
from aws_cdk import aws_apigateway as apigw
from constructs import IConstruct, IValidation

from cdk_auto_platform.models.auth import PREFLIGHT_METHOD


@jsii.implements(IAspect)
class UnprotectedMethodGuard:
    """Fails synth for a method with no authorization that is not in the public list, and names it."""

    def __init__(self, public_routes: AbstractSet[str]):
        self._public = public_routes

    def visit(self, node: IConstruct) -> None:
        if not isinstance(node, apigw.Method):
            return
        route = f"{node.http_method} {node.resource.path}"
        if _is_open(node) and route not in self._public and not _is_preflight(node):
            raise ValueError(
                f"Method {route} has no authorization and is not in the public list. Protect it with the authorization strategy "
                "or declare it public (public_commands, public_queries or public_routes)."
            )


def _is_open(method: apigw.Method) -> bool:
    return method.node.default_child.authorization_type in (None, "NONE")


def _is_preflight(method: apigw.Method) -> bool:
    """The CORS preflight carries no credentials, so it may be open, but only as a mock that calls nothing."""
    integration = method.node.default_child.integration
    return method.http_method == PREFLIGHT_METHOD and getattr(integration, "type", None) == "MOCK"


@jsii.implements(IValidation)
class SynthValidation:
    """Runs a check at synth and fails it with every message the check returns."""

    def __init__(self, check: Callable[[], List[str]]):
        self._check = check

    def validate(self) -> List[str]:
        return self._check()
