from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Match, Template
from enum import Enum

from cdk_auto_platform.models.alarms.alarm_cpu_thresholds import AlarmCpuThresholds
from cdk_auto_platform.models.monitoring.trackable_service import TrackableService
from cdk_auto_platform.packages.application_monitoring.infrastructure import ApplicationMonitoring
from cdk_auto_platform.utils.configs import PathConfig


class Services(Enum):
    RDS = "rds"


def test_application_monitoring_smoke(stack, tenant, tmp_path, monkeypatch):
    # The construct reads its Teams secret from an env file and its Lambda code from a relative asset folder.
    env_dir = tmp_path / "server/aws/cdk/.config/dev"
    env_dir.mkdir(parents=True)
    (env_dir / "ms-teams.env").write_text("monitoring_webhook_url=https://example.invalid/hook\n")
    (tmp_path / "src/services/apps/ms-teams-notifier").mkdir(parents=True)
    (tmp_path / "src/services/apps/ms-teams-notifier/index.py").write_text("def handler(event, context):\n    return None\n")
    # The jsii process resolves relative asset paths against its own cwd, so redirect them into tmp_path.
    from_asset = lambda_.Code.from_asset
    monkeypatch.setattr(lambda_.Code, "from_asset", lambda path, **kw: from_asset(str(tmp_path / path), **kw))
    monkeypatch.setattr(PathConfig, "_REPO_ROOT", str(tmp_path))
    monkeypatch.setenv("monitoring_webhook_url", "")  # registers cleanup for the value the env file loads

    metric = cloudwatch.Metric(namespace="AWS/RDS", metric_name="CPUUtilization")
    ApplicationMonitoring(stack, tenant, [TrackableService(Services.RDS, metric, AlarmCpuThresholds.DANGER)])
    template = Template.from_stack(stack)

    template.has_resource_properties(
        "AWS::CloudWatch::Alarm",
        {
            "AlarmName": "acme-demo-danger-dev-rds-CPUUtilization-alarm",
            "Threshold": 50,
            "AlarmActions": Match.any_value(),
        },
    )
    template.resource_count_is("AWS::SNS::Topic", 1)
    template.resource_count_is("AWS::SecretsManager::Secret", 1)
