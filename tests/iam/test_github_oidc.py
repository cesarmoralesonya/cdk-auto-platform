import re
from pathlib import Path

import pytest
from aws_cdk import App, Stack
from aws_cdk.assertions import Template

from cdk_auto_platform.packages.iam.github_oidc import infrastructure
from cdk_auto_platform.packages.iam.github_oidc.infrastructure import GitHubOidc

V1_LOGICAL_IDS = {
    "githuboidcgithuboidcproviderF4FEA135",
    "githuboidcgithubactionsrole6ED0EB18",
    "githuboidcecsdeploypermissionspolicy077A88A9",
}
V1_OUTPUT_ID = "githuboidcgithubactionsrolearn95FC5E54"


def synth(**kwargs) -> dict:
    stack = Stack(App(), "S")
    GitHubOidc(stack, **kwargs)
    return Template.from_stack(stack).to_json()


def trust_condition(template: dict) -> dict:
    roles = [r for r in template["Resources"].values() if r["Type"] == "AWS::IAM::Role" and "RoleName" in r["Properties"]]
    assert len(roles) == 1
    return roles[0]["Properties"]["AssumeRolePolicyDocument"]["Statement"][0]["Condition"]


# Scenario: scoped trust
def test_trust_conditions_on_audience_and_repository_subject():
    cond = trust_condition(synth(repositories=["acme/app"]))
    assert cond["StringEquals"] == {"token.actions.githubusercontent.com:aud": "sts.amazonaws.com"}
    assert cond["StringLike"] == {"token.actions.githubusercontent.com:sub": ["repo:acme/app:*"]}


def test_several_repositories_each_get_a_subject():
    cond = trust_condition(synth(repositories=["acme/app", "acme/api"]))
    assert cond["StringLike"]["token.actions.githubusercontent.com:sub"] == ["repo:acme/app:*", "repo:acme/api:*"]


# Scenario: environment scoped
def test_environments_replace_the_broad_pattern():
    cond = trust_condition(synth(repositories=["acme/app"], environments=["prod"]))
    assert cond["StringLike"]["token.actions.githubusercontent.com:sub"] == ["repo:acme/app:environment:prod"]


def test_environments_cross_every_repository():
    cond = trust_condition(synth(repositories=["acme/app", "acme/api"], environments=["prod", "uat"]))
    assert cond["StringLike"]["token.actions.githubusercontent.com:sub"] == [
        "repo:acme/app:environment:prod",
        "repo:acme/app:environment:uat",
        "repo:acme/api:environment:prod",
        "repo:acme/api:environment:uat",
    ]


# Scenario: absent list
def test_version_1_call_raises_with_the_migration():
    with pytest.raises(ValueError) as err:
        synth()
    msg = str(err.value)
    assert "repositories" in msg and 'GitHubOidc(scope, repositories=["owner/repo"])' in msg


def test_empty_list_raises():
    with pytest.raises(ValueError, match="repositories"):
        synth(repositories=[])


# Scenario: wildcard and malformed entries
@pytest.mark.parametrize("bad", ["*", "acme/*", "*/app", "acme/ap?p", "acme", "acme/app/extra", "", " acme/app", "acme/app:*", "repo:acme/app", "acme/app\n"])
def test_wildcards_and_malformed_entries_raise(bad):
    with pytest.raises(ValueError):
        synth(repositories=[bad])


def test_wildcard_message_says_wildcards_are_refused():
    with pytest.raises(ValueError, match="wildcards are refused"):
        synth(repositories=["acme/*"])


def test_a_bare_string_is_not_a_list():
    with pytest.raises(ValueError, match="list"):
        synth(repositories="acme/app")


@pytest.mark.parametrize("bad", ["", "*", "pro*d", "a:b", " prod", "prod\n"])
def test_bad_environment_names_raise(bad):
    with pytest.raises(ValueError, match="environment"):
        synth(repositories=["acme/app"], environments=[bad])


def test_empty_environments_list_raises_rather_than_widening():
    with pytest.raises(ValueError, match="environment"):
        synth(repositories=["acme/app"], environments=[])


# Scenario: snapshot of the logical ids
def test_logical_ids_match_version_1():
    t = synth(repositories=["acme/app"])
    assert V1_LOGICAL_IDS <= set(t["Resources"])
    assert t["Outputs"].keys() == {V1_OUTPUT_ID}


# 1.2 the package carries no product or account string
def test_package_source_has_no_product_or_account_string():
    source = Path(infrastructure.__file__).read_text()
    assert not re.search(r"\b\d{12}\b", source), "account id found"
    for product in ("xtellaris", "iden-q", "idenq", "iden_q"):
        assert product not in source.lower()
