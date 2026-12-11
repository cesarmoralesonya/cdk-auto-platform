from enum import Enum
from typing import Callable, Collection, Mapping, Optional, Sequence, Union

from aws_cdk import Annotations, Aspects, Duration, Token
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from constructs import Construct

from cdk_auto_platform.utils.construct_path import HandBuiltPaths, PathCollisionValidation, coerce_enum

DEFAULT_PERIOD = Duration.minutes(5)

#: The alarm kinds, in the order the alarms are created. Passing all of them is the default.
ALARM_KINDS = ("Errors", "Throttles", "Duration")

#: The longest alarm name CloudWatch accepts.
MAX_ALARM_NAME_LENGTH = 255

#: The construct id of the dashboard; an alarm id may not take it while the dashboard exists.
DASHBOARD_ID = "Dashboard"

#: The longest alarm description CloudWatch accepts (PutMetricAlarm, AlarmDescription).
MAX_ALARM_DESCRIPTION_LENGTH = 1024

#: The longest no_alarms_reason: a library choice, long enough for a sentence and short enough for one synth line.
MAX_NO_ALARMS_REASON_LENGTH = 200

#: The metadata entry that records why a construct creates no alarms.
NO_ALARMS_METADATA = "cdk-auto-platform:no-alarms-reason"

AlarmId = Union[str, Callable[[str], str]]

_PATH_REMEDY = (
    "Rename the other construct, give each instance its own alarm_ids and dashboard=False on all but one, "
    "or pass construct_path='nested' (the default)."
)


class LambdaObservabilityConstructPath(str, Enum):
    """Where the resources sit in the construct tree, which is what ``Metadata.aws:cdk:path`` reports.

    ``NESTED`` is the 2.6.0 behaviour: ``<id>/<alarm id>/Resource``. ``HAND_BUILT`` drops the ``<id>`` level, so an
    alarm reads ``<alarm id>/Resource`` as it does when it is created directly in the caller's scope. Neither changes a
    logical id.
    """

    NESTED = "nested"
    HAND_BUILT = "hand_built"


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
            f"Valid kinds: {list(ALARM_KINDS)}. To create no alarms on purpose, pass no_alarms_reason "
            "with the reason instead of an empty list."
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


def _alarm_description(alarm_description: Callable[[str, str], str], key: str, kind: str) -> str:
    value = alarm_description(key, kind)
    if not isinstance(value, str):
        raise ValueError(f"The alarm description for {key}/{kind} must be a string, got {type(value).__name__}.")
    if not value.strip():
        raise ValueError(
            f"The alarm description for {key}/{kind} is blank. "
            f"Return a description of 1 to {MAX_ALARM_DESCRIPTION_LENGTH} characters."
        )
    if len(value) > MAX_ALARM_DESCRIPTION_LENGTH:
        raise ValueError(
            f"The alarm description for {key}/{kind} has {len(value)} characters; "
            f"CloudWatch allows at most {MAX_ALARM_DESCRIPTION_LENGTH}."
        )
    return value


def _check_reason(reason, conflicts: Mapping[str, bool]) -> None:
    """Validate no_alarms_reason and refuse every option that would configure alarms that do not exist."""
    if not isinstance(reason, str) or not reason.strip() or Token.is_unresolved(reason):
        shown = "an unresolved token" if isinstance(reason, str) and reason.strip() else repr(reason)
        raise ValueError(
            f"no_alarms_reason must be a literal, non blank text of at most {MAX_NO_ALARMS_REASON_LENGTH} "
            f"characters that says why no alarm is created, got {shown}."
        )
    if not reason.isprintable():
        raise ValueError(
            "no_alarms_reason must be one line of printable characters: a newline or another control character "
            "could forge a second line in the synth output. Remove it."
        )
    if len(reason) > MAX_NO_ALARMS_REASON_LENGTH:
        raise ValueError(
            f"no_alarms_reason has {len(reason)} characters; the most allowed is {MAX_NO_ALARMS_REASON_LENGTH}. "
            "Shorten it to one sentence."
        )
    for option, given in conflicts.items():
        if given:
            raise ValueError(
                f"no_alarms_reason creates no alarms, so it cannot be combined with {option}. "
                f"Remove {option}, or remove no_alarms_reason to create alarms."
            )


def _check_dashboard_and_reason(dashboard, dashboard_name, reason, conflicts: Mapping[str, bool]) -> None:
    """Refuse a dashboard that is not a boolean, a name without a dashboard, and an invalid or conflicting reason."""
    if not isinstance(dashboard, bool):
        raise ValueError(f"dashboard must be a boolean (True keeps the dashboard), got {dashboard!r}.")
    if not dashboard and dashboard_name is not None:
        raise ValueError("dashboard_name was given with dashboard=False: a name needs a dashboard. Remove one.")
    if reason is not None:
        _check_reason(reason, conflicts)


def _plan(keys, kinds, alarm_ids, alarm_name, alarm_description, dashboard) -> dict:
    """Resolve every id, name and description before anything is created, so a refusal leaves no partial tree."""
    if alarm_name is not None and not callable(alarm_name):
        raise ValueError(
            f"alarm_name must be a callable taking (function name, kind) and returning the name, got {alarm_name!r}."
        )
    if alarm_description is not None and not callable(alarm_description):
        raise ValueError(
            "alarm_description must be a callable taking (function name, kind) and returning the description, "
            f"got {alarm_description!r}."
        )
    plan: dict = {}
    ids: dict = {DASHBOARD_ID: "the dashboard"} if dashboard else {}
    names: dict = {}
    for key in keys:
        for kind in kinds:
            cid = _construct_id(alarm_ids, key, kind)
            if cid in ids:
                raise ValueError(
                    f"Construct id '{cid}' is used by {ids[cid]} and by {key}/{kind}. Give each alarm its own id."
                )
            ids[cid] = f"{key}/{kind}"
            description = f"{kind} for the Lambda function {key}"
            if alarm_description is not None:
                description = _alarm_description(alarm_description, key, kind)
            name = None
            if alarm_name is not None:
                name = _alarm_name(alarm_name, key, kind)
                if name in names:
                    raise ValueError(
                        f"Alarm name '{name}' is used by {names[name]} and by {key}/{kind}. "
                        "Give each alarm its own name."
                    )
                names[name] = f"{key}/{kind}"
            plan[(key, kind)] = (cid, name, description)
    return plan


class LambdaObservability(Construct):
    """Errors, throttles and duration alarms per function, and one dashboard for all of them.

    Opt in and additive: the functions are not modified (tracing included). Place it in a stack of its own so the
    alarms do not count against the function stack's resource limit.

    Cost: each alarm is a flat monthly charge, so three per function by default; see docs/lambda-observability.md.

    Without `alarm_kinds`, `alarm_ids`, `alarm_name`, `alarm_description`, `dashboard` and `no_alarms_reason` the
    output is the one of 2.4.0. The options reproduce a set of alarms that is already deployed: which kinds exist,
    the construct id, the name and the description of each, and whether the construct owns the dashboard.
    `no_alarms_reason` is the one explicit way to create no alarms: it needs a literal reason, which is printed as a
    warning at synth and kept in the construct metadata.

    `construct_path="hand_built"` reports every alarm, and the dashboard, without the construct id in
    `Metadata.aws:cdk:path`, as if they had been created directly in the caller's scope. It changes no logical id and no
    property, and it fails synth when another construct reports or owns one of those paths.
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
        alarm_description: Optional[Callable[[str, str], str]] = None,
        dashboard: bool = True,
        no_alarms_reason: Optional[str] = None,
        construct_path: LambdaObservabilityConstructPath | str = LambdaObservabilityConstructPath.NESTED,
    ) -> None:
        # Validated before the construct is created, so a refusal leaves no child in the scope.
        path_mode = coerce_enum(
            "LambdaObservability",
            LambdaObservabilityConstructPath,
            "construct_path",
            construct_path,
            "'nested' keeps the 2.6.0 paths, 'hand_built' reports the resources without the construct id.",
        )
        super().__init__(scope, construct_id)
        _check_dashboard_and_reason(
            dashboard,
            dashboard_name,
            no_alarms_reason,
            {
                "alarm_kinds": alarm_kinds is not None,
                "alarm_ids": alarm_ids is not None,
                "alarm_name": alarm_name is not None,
                "alarm_description": alarm_description is not None,
                "alarm_topic": alarm_topic is not None,
            },
        )
        keys = [_key(f) for f in functions]
        timeouts = timeouts or {}
        _validate(functions, keys, timeouts, duration_ratio, errors_threshold, throttles_threshold, evaluation_periods)
        kinds = () if no_alarms_reason is not None else _kinds(alarm_kinds)
        alarm_ids = alarm_ids or {}
        _check_ids(alarm_ids, kinds)
        plan = _plan(keys, kinds, alarm_ids, alarm_name, alarm_description, dashboard)
        self.no_alarms_reason: Optional[str] = no_alarms_reason
        self.dashboard: Optional[cloudwatch.Dashboard] = None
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
                cid, name, description = plan[(key, kind)]
                group.append(self._alarm(cid, metric, threshold, evaluation_periods, name, description))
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
        if dashboard:
            self.dashboard = cloudwatch.Dashboard(
                self,
                DASHBOARD_ID,
                dashboard_name=dashboard_name,
                widgets=[widgets[i : i + 3] for i in range(0, len(widgets), 3)],
            )
        if no_alarms_reason is not None:
            self._declare_no_alarms(no_alarms_reason)
        if path_mode is LambdaObservabilityConstructPath.HAND_BUILT:
            # An aspect, not a pass here: the tree is open, a consumer can add an alarm under the construct later.
            Aspects.of(self).add(HandBuiltPaths(self))
            self.node.add_validation(PathCollisionValidation(self, LambdaObservability, _PATH_REMEDY))

    def _declare_no_alarms(self, reason: str) -> None:
        """Make the absence of alarms visible: a synth warning and a metadata entry."""
        Annotations.of(self).add_warning(f"No alarms are created on purpose: {reason}")
        self.node.add_metadata(NO_ALARMS_METADATA, reason)

    def _alarm(
        self,
        cid: str,
        metric: cloudwatch.IMetric,
        threshold: float,
        periods: int,
        name: Optional[str],
        description: str,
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
            alarm_description=description,
        )
