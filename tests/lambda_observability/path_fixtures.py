"""Fixtures of change add-lambda-observability-construct-path: the default 2.6.0 layout and the measured product layout."""

from aws_cdk import App, Duration, Stack
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns

from cdk_auto_platform.packages.lambda_observability.observability import LambdaObservability

PATH_CONTEXT = {"aws:cdk:enable-path-metadata": True}
PATH_KEY = "aws:cdk:path"


def path_stack(name: str = "S", enabled: bool = True) -> Stack:
    return Stack(App(context=PATH_CONTEXT if enabled else {}), name)


def function(scope, cid: str, timeout: int = 30) -> lambda_.Function:
    return lambda_.Function(
        scope,
        cid,
        function_name=cid,
        runtime=lambda_.Runtime.PYTHON_3_12,
        handler="index.handler",
        code=lambda_.Code.from_inline("def handler(e, c): return 1"),
        timeout=Duration.seconds(timeout),
    )


def default_fixture(stack: Stack, construct_id: str = "Obs", **kwargs) -> LambdaObservability:
    """Two functions, the three alarm kinds, an alarm topic and the dashboard: every resource kind of the package."""
    return LambdaObservability(
        stack,
        construct_id,
        functions=[function(stack, "alpha"), function(stack, "beta", timeout=10)],
        alarm_topic=sns.Topic(stack, "Topic"),
        **kwargs,
    )


def default_template(**kwargs) -> dict:
    """The template the 2.6.0 snapshot pins: path metadata on, every default."""
    stack = path_stack()
    default_fixture(stack, **kwargs)
    return App.of(stack).synth().get_stack_by_name("S").template
