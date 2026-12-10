from typing import Mapping, Optional, Sequence

from aws_cdk import Duration, Token
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from constructs import Construct

DEFAULT_PERIOD = Duration.minutes(5)


def _key(fn: lambda_.IFunction) -> str:
    """The name that identifies a function: its physical name when it has one, else its construct id."""
    for candidate in (fn.function_name, getattr(fn.node.default_child, "function_name", None)):
        if isinstance(candidate, str) and not Token.is_unresolved(candidate):
            return candidate
    return fn.node.id


def _timeout(fn: lambda_.IFunction, key: str, timeouts: Mapping[str, Duration]) -> Duration:
    timeout = getattr(fn, "timeout", None)
    if key in timeouts and timeout is not None:
        raise ValueError(f"Function '{key}' exposes its own timeout; remove it from timeouts so the alarm uses the real one.")
    if key in timeouts:
        return timeouts[key]
    if timeout is None:
        raise ValueError(
            f"Function '{key}' does not expose its timeout (an imported function, or one left on the default). "
            f"Pass timeouts={{'{key}': Duration.seconds(...)}} so the duration alarm has a threshold."
        )
    return timeout


def _validate(functions, keys, timeouts, duration_ratio, errors_threshold, throttles_threshold, evaluation_periods) -> None:
    if not functions:
        raise ValueError("LambdaObservability received an empty list: there is nothing to monitor. Pass the functions.")
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise ValueError(f"Duplicate function names: {dupes}. Each function must be listed once with its own name.")
    if not 0 < duration_ratio <= 1:
        raise ValueError(f"duration_ratio must be greater than 0 and at most 1, got {duration_ratio}.")
    if errors_threshold <= 0 or throttles_threshold <= 0:
        raise ValueError("errors_threshold and throttles_threshold must be greater than 0.")
    if evaluation_periods < 1:
        raise ValueError("evaluation_periods must be at least 1.")
    unknown = sorted(set(timeouts) - set(keys))
    if unknown:
        raise ValueError(f"timeouts names functions that are not listed: {unknown}. Check the spelling against the function names.")


class LambdaObservability(Construct):
    """Errors, throttles and duration alarms per function, and one dashboard for all of them.

    Opt in and additive: the functions are not modified (tracing included). Place it in a stack of its own so the
    alarms do not count against the function stack's resource limit.

    Cost: each alarm is a flat monthly charge, so three per function; see docs/lambda-observability.md.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        functions: Sequence[lambda_.IFunction],
        errors_threshold: float = 1,
        throttles_threshold: float = 1,
        duration_ratio: float = 0.8,
        period: Duration = DEFAULT_PERIOD,
        evaluation_periods: int = 1,
        timeouts: Optional[Mapping[str, Duration]] = None,
        alarm_topic: Optional[sns.ITopic] = None,
        dashboard_name: Optional[str] = None,
    ) -> None:
        super().__init__(scope, construct_id)
        keys = [_key(f) for f in functions]
        timeouts = timeouts or {}
        _validate(functions, keys, timeouts, duration_ratio, errors_threshold, throttles_threshold, evaluation_periods)
        self.alarms: dict[str, list[cloudwatch.Alarm]] = {}
        widgets = []
        for fn, key in zip(functions, keys):
            limit = _timeout(fn, key, timeouts)
            errors = self._alarm(
                key, "Errors", fn.metric_errors(period=period, statistic="Sum"), errors_threshold, evaluation_periods
            )
            throttles = self._alarm(
                key, "Throttles", fn.metric_throttles(period=period, statistic="Sum"), throttles_threshold,
                evaluation_periods,
            )
            duration = self._alarm(
                key, "Duration", fn.metric_duration(period=period, statistic="Maximum"),
                limit.to_milliseconds() * duration_ratio, evaluation_periods,
            )
            self.alarms[key] = [errors, throttles, duration]
            widgets.append(
                cloudwatch.GraphWidget(
                    title=key,
                    width=8,
                    left=[fn.metric_errors(period=period), fn.metric_throttles(period=period)],
                    right=[fn.metric_duration(period=period, statistic="Maximum")],
                    right_annotations=[cloudwatch.HorizontalAnnotation(value=limit.to_milliseconds(), label="timeout")],
                )
            )
        if alarm_topic is not None:
            action = cw_actions.SnsAction(alarm_topic)
            for group in self.alarms.values():
                for alarm in group:
                    alarm.add_alarm_action(action)
        self.dashboard = cloudwatch.Dashboard(
            self, "Dashboard", dashboard_name=dashboard_name, widgets=[widgets[i : i + 3] for i in range(0, len(widgets), 3)]
        )

    def _alarm(self, key: str, kind: str, metric: cloudwatch.IMetric, threshold: float, periods: int) -> cloudwatch.Alarm:
        return cloudwatch.Alarm(
            self,
            f"{key}-{kind}",
            metric=metric,
            threshold=threshold,
            evaluation_periods=periods,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            alarm_description=f"{kind} for the Lambda function {key}",
        )
