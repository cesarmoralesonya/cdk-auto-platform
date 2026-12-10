from dataclasses import dataclass
from typing import Optional

from aws_cdk import Duration
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_sns as sns
from constructs import Construct

DEFAULT_PERIOD = Duration.minutes(5)


def _positive(name: str, value) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"ApiAlarms.{name} must be a positive integer, got {value!r}.")


@dataclass(frozen=True)
class ApiAlarms:
    """Opt in alarms on the stage. Every number is written by the adopter: the library has no default.

    REST APIs publish no separate 429 metric: throttled requests are counted in 4XXError, so the client error alarm
    is the one that sees throttling, together with every other 4xx.
    """

    server_error_threshold: int
    client_error_threshold: int
    evaluation_periods: int
    topic: Optional[sns.ITopic] = None

    def __post_init__(self):
        _positive("server_error_threshold", self.server_error_threshold)
        _positive("client_error_threshold", self.client_error_threshold)
        _positive("evaluation_periods", self.evaluation_periods)


def add_alarms(scope: Construct, stage: apigw.Stage, alarms: ApiAlarms) -> None:
    pairs = (
        ("ServerErrors", stage.metric_server_error(period=DEFAULT_PERIOD, statistic="Sum"), alarms.server_error_threshold),
        ("ClientErrors", stage.metric_client_error(period=DEFAULT_PERIOD, statistic="Sum"), alarms.client_error_threshold),
    )
    for alarm_id, metric, threshold in pairs:
        alarm = cloudwatch.Alarm(
            scope,
            alarm_id,
            metric=metric,
            threshold=threshold,
            evaluation_periods=alarms.evaluation_periods,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        if alarms.topic is not None:
            alarm.add_alarm_action(cw_actions.SnsAction(alarms.topic))
