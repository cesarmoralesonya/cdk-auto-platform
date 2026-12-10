from typing import Any, Callable, Sequence

import jsii
from aws_cdk import IAspect, Stack
from aws_cdk import aws_apigateway as apigw
from constructs import IConstruct

from cdk_auto_platform.models.auth import AuthSpec


@jsii.implements(IAspect)
class MeteredMethodGuard:
    """Fails synth for a method of a metered group that does not require a key, except the CORS preflight (A9)."""

    def __init__(self, auth_spec: AuthSpec):
        self._spec = auth_spec

    def visit(self, node: IConstruct) -> None:
        if not isinstance(node, apigw.Method):
            return
        method, path = node.http_method, node.resource.path
        try:
            group = self._spec.group_for(method, path)
        except ValueError:
            return  # a route no group covers is the business of the unprotected method guard
        if group.requires_key(method) and node.node.default_child.api_key_required is not True:
            raise ValueError(
                f"Method {method} {path} belongs to the metered group {group.name!r} but does not require an API key. "
                "Every method of a metered group requires the key except the CORS preflight (OPTIONS)."
            )


@jsii.implements(IAspect)
class NoKeyInTemplateGuard:
    """Fails synth for a key value in the template and for a key attached to a plan of this API: keys are created at runtime."""

    def __init__(self, plan_ids: Callable[[], Sequence[Any]]):
        self._plan_ids = plan_ids

    def visit(self, node: IConstruct) -> None:
        if isinstance(node, apigw.CfnApiKey) and node.value is not None:
            raise ValueError(f"{node.node.path} sets a key value. A key value would live in the template and in version control; create keys at runtime and never accept a key value as a parameter.")
        if isinstance(node, apigw.CfnUsagePlanKey) and self._is_ours(node):
            raise ValueError(f"{node.node.path} attaches a key to a usage plan of this API in the template. Keys are issued at runtime with grant_manage_keys, never created by the stack.")

    def _is_ours(self, node: apigw.CfnUsagePlanKey) -> bool:
        stack = Stack.of(node)
        target = stack.resolve(node.usage_plan_id)
        return any(stack.resolve(plan_id) == target for plan_id in self._plan_ids())
