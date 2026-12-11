from typing import Callable, Collection, Mapping, Optional, Sequence, Union

from aws_cdk import Duration, Token
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from constructs import Construct

DEFAULT_PERIOD = Duration.minutes(5)

#: The alarm kinds, in the order the alarms are created. Passing all of them is the default.
ALARM_KINDS = ("Errors", "Throttles", "Duration")

#: The longest alarm name CloudWatch accepts.
MAX_ALARM_NAME_LENGTH = 255

#: The construct id of the dashboard; an alarm id may not take it.
DASHBOARD_ID = "Dashboard"

AlarmId = Union[str, Callable[[str], str]]


def _key(fn: lambda_.IFunction) -> str:
    """The name that identifies a function: its physical name when it has one, else its construct id."""
    for candidate in (fn.function_name, getattr(fn.node.default_child, "function_name", None)):
        if isinstance(candidate, str) and not Token.is_unresolved(candidate):
            return candidate
    return fn.node.id


def _timeout(fn: lambda_.IFunction, key: str, timeouts: Mapping[str, Duration], required: bool) -> Optional[Duration]:
    """The timeout of a function; None only when no duration alarm needs it and the function does not expose one."""
    timeout = getattr(fn, "timeout", None)
    if key in timeouts and timeout is not None:
        raise ValueError(
            f"Function '{key}' exposes its own timeout; remove it from timeouts so the alarm uses the real one."
        )
    if key in timeouts:
        return timeouts[key]
    if timeout is None and not required:
        return None
    if timeout is None:
        raise ValueError(
            f"Function '{key}' does not expose its timeout (an imported function, or one left on the default). "
            f"Pass timeouts={{'{key}': Duration.seconds(...)}} so the duration alarm has a threshold."
        )
    return timeout


def _validate(
    functions, keys, timeouts, duration_ratio, errors_threshold, throttles_threshold, evaluation_periods
) -> None:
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
        raise ValueError(
            f"timeouts names functions that are not listed: {unknown}. Check the spelling against the function names."
        )


def _kinds(alarm_kinds: Optional[Collection[str]]) -> tuple:
    """The requested kinds in creation order; all of them when none are given."""
    if alarm_kinds is None:
        return ALARM_KINDS
    if isinstance(alarm_kinds, (str, bytes)):
        raise ValueError(
            f"alarm_kinds must be a list of kinds, not the text {alarm_kinds!r}. Valid kinds: {list(ALARM_KINDS)}."
        )
    requested = list(alarm_kinds)
    if not requested:
        raise ValueError(
            "At least one alarm kind is required: an empty alarm_kinds would silence every alarm. "
            f"Valid kinds: {list(ALARM_KINDS)}."
        )
    unknown = sorted({str(k) for k in requested if k not in ALARM_KINDS})
    if unknown:
        raise ValueError(f"Unknown alarm kind(s) {unknown}. Valid kinds: {list(ALARM_KINDS)}.")
    repeated = sorted({k for k in requested if requested.count(k) > 1})
    if repeated:
        raise ValueError(f"Alarm kind(s) {repeated} listed more than once. List each kind once.")
    return tuple(kind for kind in ALARM_KINDS if kind in requested)


def _check_ids(alarm_ids: Mapping[str, AlarmId], kinds: tuple) -> None:
    unknown = sorted(str(k) for k in alarm_ids if k not in ALARM_KINDS)
    if unknown:
        raise ValueError(f"alarm_ids names unknown alarm kind(s) {unknown}. Valid kinds: {list(ALARM_KINDS)}.")
    unused = sorted(k for k in alarm_ids if k not in kinds)
    if unused:
        raise ValueError(
            f"alarm_ids gives an id to kind(s) {unused} that alarm_kinds does not create. "
            f"Requested kinds: {list(kinds)}."
        )


def _construct_id(alarm_ids: Mapping[str, AlarmId], key: str, kind: str) -> str:
    spec = alarm_ids.get(kind)
    if spec is None:
        return f"{key}-{kind}"
    value = f"{key}-{spec}" if isinstance(spec, str) else spec(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"The construct id for {key}/{kind} must be a non blank string, got {value!r}.")
    return value


def _alarm_name(alarm_name: Callable[[str, str], str], key: str, kind: str) -> str:
    value = alarm_name(key, kind)
    if not isinstance(value, str):
        raise ValueError(f"The alarm name for {key}/{kind} must be a string, got {type(value).__name__}.")
    if not value.strip():
        raise ValueError(
            f"The alarm name for {key}/{kind} is blank. Return a name of 1 to {MAX_ALARM_NAME_LENGTH} characters."
        )
    if len(value) > MAX_ALARM_NAME_LENGTH:
        raise ValueError(
            f"The alarm name for {key}/{kind} has {len(value)} characters; "
            f"CloudWatch allows at most {MAX_ALARM_NAME_LENGTH}."
        )
    return value


def _plan(keys, kinds, alarm_ids, alarm_name) -> dict:
    """Resolve every id and name before anything is created, so a refusal leaves no partial construct tree."""
    if alarm_name is not None and not callable(alarm_name):
        raise ValueError(
            f"alarm_name must be a callable taking (function name, kind) and returning the name, got {alarm_name!r}."
        )
    plan: dict = {}
    ids: dict = {DASHBOARD_ID: "the dashboard"}
    names: dict = {}
    for key in keys:
        for kind in kinds:
            cid = _construct_id(alarm_ids, key, kind)
            if cid in ids:
                raise ValueError(
                    f"Construct id '{cid}' is used by {ids[cid]} and by {key}/{kind}. Give each alarm its own id."
                )
            ids[cid] = f"{key}/{kind}"
            name = None
            if alarm_name is not None:
                name = _alarm_name(alarm_name, key, kind)
                if name in names:
                    raise ValueError(
                        f"Alarm name '{name}' is used by {names[name]} and by {key}/{kind}. "
                        "Give each alarm its own name."
                    )
                names[name] = f"{key}/{kind}"
            plan[(key, kind)] = (cid, name)
    return plan


class LambdaObservability(Construct):
    """Errors, throttles and duration alarms per function, and one dashboard for all of them.

    Opt in and additive: the functions are not modified (tracing included). Place it in a stack of its own so the
    alarms do not count against the function stack's resource limit.

    Cost: each alarm is a flat monthly charge, so three per function by default; see docs/lambda-observability.md.

    Without `alarm_kinds`, `alarm_ids` and `alarm_name` the output is the one of 2.4.0. The three options reproduce
    a set of alarms that is already deployed: which kinds exist, the construct id of each and the alarm name.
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
        alarm_kinds: Optional[Collection[str]] = None,
        alarm_ids: Optional[Mapping[str, AlarmId]] = None,
        alarm_name: Optional[Callable[[str, str], str]] = None,
    ) -> None:
        super().__init__(scope, construct_id)
        keys = [_key(f) for f in functions]
        timeouts = timeouts or {}
        _validate(functions, keys, timeouts, duration_ratio, errors_threshold, throttles_threshold, evaluation_periods)
        kinds = _kinds(alarm_kinds)
        alarm_ids = alarm_ids or {}
        _check_ids(alarm_ids, kinds)
        plan = _plan(keys, kinds, alarm_ids, alarm_name)
        self.alarms: dict[str, list[cloudwatch.Alarm]] = {}
        widgets = []
        for fn, key in zip(functions, keys):
            limit = _timeout(fn, key, timeouts, required="Duration" in kinds)
            specs = {
                "Errors": lambda: (fn.metric_errors(period=period, statistic="Sum"), errors_threshold),
                "Throttles": lambda: (fn.metric_throttles(period=period, statistic="Sum"), throttles_threshold),
                "Duration": lambda: (
                    fn.metric_duration(period=period, statistic="Maximum"),
                    limit.to_milliseconds() * duration_ratio,
                ),
            }
            group = []
            for kind in kinds:
                metric, threshold = specs[kind]()
                cid, name = plan[(key, kind)]
                group.append(self._alarm(cid, key, kind, metric, threshold, evaluation_periods, name))
            self.alarms[key] = group
            annotations = (
                [cloudwatch.HorizontalAnnotation(value=limit.to_milliseconds(), label="timeout")]
                if limit is not None
                else None
            )
            widgets.append(
                cloudwatch.GraphWidget(
                    title=key,
                    width=8,
                    left=[fn.metric_errors(period=period), fn.metric_throttles(period=period)],
                    right=[fn.metric_duration(period=period, statistic="Maximum")],
                    right_annotations=annotations,
                )
            )
        if alarm_topic is not None:
            action = cw_actions.SnsAction(alarm_topic)
            for group in self.alarms.values():
                for alarm in group:
                    alarm.add_alarm_action(action)
        self.dashboard = cloudwatch.Dashboard(
            self,
            DASHBOARD_ID,
            dashboard_name=dashboard_name,
            widgets=[widgets[i : i + 3] for i in range(0, len(widgets), 3)],
        )

    def _alarm(
        self,
        cid: str,
        key: str,
        kind: str,
        metric: cloudwatch.IMetric,
        threshold: float,
        periods: int,
        name: Optional[str],
    ) -> cloudwatch.Alarm:
        return cloudwatch.Alarm(
            self,
            cid,
            alarm_name=name,
            metric=metric,
            threshold=threshold,
            evaluation_periods=periods,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            alarm_description=f"{kind} for the Lambda function {key}",
        )
