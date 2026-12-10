import re
from typing import Optional, Sequence

from aws_cdk import aws_iam as iam, CfnOutput, Aws
from constructs import Construct

_REPOSITORY = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9._-]+\Z")
_ENVIRONMENT = re.compile(r"^[A-Za-z0-9._-]+\Z")
_WILDCARDS = ("*", "?")

_MIGRATION = (
    "Migrate from version 1 by listing the repositories allowed to assume the role: "
    'GitHubOidc(scope, repositories=["owner/repo"]) and, optionally, '
    'environments=["prod"] to limit the trust to those GitHub environments.'
)


def _as_list(value, argument: str) -> list:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"GitHubOidc: {argument} must be a list of strings. {_MIGRATION}")
    return list(value)


def _validate_repositories(repositories: Optional[Sequence[str]]) -> list:
    if repositories is None:
        raise ValueError(
            "GitHubOidc: repositories is required. Without it the role would trust every "
            f"repository on github.com. {_MIGRATION}"
        )
    items = _as_list(repositories, "repositories")
    if not items:
        raise ValueError(f"GitHubOidc: repositories must not be empty. {_MIGRATION}")
    for item in items:
        if not isinstance(item, str):
            raise ValueError(f"GitHubOidc: repositories entries must be strings, got {item!r}.")
        if any(w in item for w in _WILDCARDS):
            raise ValueError(
                f"GitHubOidc: repository {item!r} contains a wildcard; wildcards are refused. "
                "List each repository as owner/repo."
            )
        if not _REPOSITORY.match(item):
            raise ValueError(f"GitHubOidc: repository {item!r} is not in the form owner/repo.")
    return items


def _validate_environments(environments: Optional[Sequence[str]]) -> Optional[list]:
    if environments is None:
        return None
    items = _as_list(environments, "environments")
    if not items:
        raise ValueError(
            "GitHubOidc: environments must not be empty when given; pass None to trust "
            "every environment of the listed repositories."
        )
    for item in items:
        if not isinstance(item, str) or not _ENVIRONMENT.match(item):
            raise ValueError(
                f"GitHubOidc: environment {item!r} is not valid; use a plain GitHub environment name "
                "without wildcards or colons."
            )
    return items


def _subjects(repositories: list, environments: Optional[list]) -> list:
    if environments is None:
        return [f"repo:{repo}:*" for repo in repositories]
    return [f"repo:{repo}:environment:{env}" for repo in repositories for env in environments]


class GitHubOidc(Construct):
    """IAM role assumable from GitHub Actions, scoped to the given repositories.

    Args:
        repositories: required, non empty list of ``owner/repo``. Wildcards are refused.
        environments: optional list of GitHub environment names. When given, only
            workflows running in those environments can assume the role.
    """

    def __init__(
        self,
        scope: Construct,
        repositories: Optional[Sequence[str]] = None,
        environments: Optional[Sequence[str]] = None,
        **kwargs,
    ):
        repos = _validate_repositories(repositories)
        envs = _validate_environments(environments)
        super().__init__(scope, "github-oidc", **kwargs)

        OIDC_PROVIDER_NAME = "github-oidc-provider"

        github_oidc = iam.OpenIdConnectProvider(
            self,
            OIDC_PROVIDER_NAME,
            url="https://token.actions.githubusercontent.com",
            client_ids=["sts.amazonaws.com"],
            thumbprints=["6938fd4d98bab03faadb97b34396831e3780aea1"],
        )

        assume_role_policy_document = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {
                        "Federated": github_oidc.open_id_connect_provider_arn
                    },
                    "Action": ["sts:AssumeRoleWithWebIdentity"],
                    "Condition": {
                        "StringEquals": {
                            "token.actions.githubusercontent.com:aud": (
                                "sts.amazonaws.com"
                            )
                        },
                        "StringLike": {
                            "token.actions.githubusercontent.com:sub": _subjects(
                                repos, envs
                            )
                        },
                    },
                }
            ],
        }

        ROLE_NAME = "github-actions-role"

        role = iam.CfnRole(
            self,
            ROLE_NAME,
            role_name=ROLE_NAME,
            assume_role_policy_document=assume_role_policy_document,
            description=("IAM Role for GitHub Actions"),
        )

        ECS_DEPLOY_PERMISSIONS_POLICY_NAME = "ecs-deploy-permissions-policy"
        account_arn = f"arn:aws:ecs:{Aws.REGION}:{Aws.ACCOUNT_ID}"
        iam.CfnPolicy(
            self,
            ECS_DEPLOY_PERMISSIONS_POLICY_NAME,
            policy_name=ECS_DEPLOY_PERMISSIONS_POLICY_NAME,
            roles=[role.ref],
            policy_document={
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Sid": "EcsDeployPermissions",
                        "Effect": "Allow",
                        "Action": [
                            "ecs:UpdateService",
                            "ecs:DescribeServices",
                            "ecs:ListServices",
                            "ecs:ListTasks",
                            "ecs:RegisterTaskDefinition",
                            "ecs:RunTask",
                            "ecs:DescribeTasks",
                            "ecs:DescribeTaskDefinition",
                            "ecs:ListTaskDefinitions",
                        ],
                        "Resource": [
                            (
                                f"{account_arn}:service"
                                "/*-*-ecs-cluster"
                                "/*-*-*-container-service"
                            ),
                            (f"{account_arn}:cluster" "/*-*-ecs-cluster"),
                            (f"{account_arn}:task-definition/*"),
                        ],
                    }
                ],
            },
        )

        OUTPUT_NAME = "github-actions-role-arn"

        CfnOutput(
            self,
            OUTPUT_NAME,
            value=github_oidc.open_id_connect_provider_arn,
            description="IAM Role ARN created for GitHub Actions",
        )
