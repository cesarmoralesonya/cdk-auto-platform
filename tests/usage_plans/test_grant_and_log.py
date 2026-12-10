import json

import pytest
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_iam as iam
from aws_cdk import aws_logs as logs
from aws_cdk.assertions import Match, Template

from cdk_auto_platform.packages.usage_plans import key_usage_log_format
from tests.usage_plans.support import BASIC, GOLD, build, resources

ALLOWED = {"apigateway:POST", "apigateway:PATCH"}


def _role(built):
    return iam.Role(built.stack, "Runtime", assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"))


def _statements(built):
    policies = resources(built, "AWS::IAM::Policy")
    out = []
    for policy in policies.values():
        for statement in policy["Properties"]["PolicyDocument"]["Statement"]:
            actions = statement["Action"] if isinstance(statement["Action"], list) else [statement["Action"]]
            resource = statement["Resource"] if isinstance(statement["Resource"], list) else [statement["Resource"]]
            out.append((statement["Effect"], sorted(actions), [json.dumps(r, sort_keys=True) for r in resource]))
    return out


def _granted(built):
    pairs = set()
    for effect, actions, resource in _statements(built):
        assert effect == "Allow"
        pairs |= {(a, r) for a in actions for r in resource}
    return pairs


# Requirement: The key management grant is narrow
class TestGrantManageKeys:
    def test_the_policy_lists_exactly_the_allowed_actions(self):
        built = build(tiers=(GOLD,))
        built.plans.grant_manage_keys(_role(built))
        pairs = _granted(built)
        assert {action for action, _ in pairs} == ALLOWED
        assert len(pairs) == 3

    def test_attachment_is_limited_to_the_plan_key_collections_of_this_api(self):
        built = build(tiers=(GOLD, BASIC))
        built.plans.grant_manage_keys(_role(built))
        attach = [r for a, r in _granted(built) if a == "apigateway:POST" and "usageplans" in r]
        assert len(attach) == 2
        plan_ids = set(resources(built, "AWS::ApiGateway::UsagePlan"))
        for resource in attach:
            assert '"/keys"' in resource and "/usageplans/" in resource
            assert sum(pid in resource for pid in plan_ids) == 1
            assert "usageplans/*" not in resource and "*" not in resource

    def test_creating_a_key_is_allowed_on_the_key_collection_and_updating_on_key_ids(self):
        built = build(tiers=(GOLD,))
        built.plans.grant_manage_keys(_role(built))
        text = " ".join(r for _, r in _granted(built))
        assert "/apikeys" in text

    def test_no_action_deletes_or_reads_or_widens_and_no_resource_is_a_bare_wildcard(self):
        built = build(tiers=(GOLD, BASIC))
        built.plans.grant_manage_keys(_role(built))
        for action, resource in _granted(built):
            assert action in ALLOWED
            assert not action.endswith("*") and "DELETE" not in action and "GET" not in action
            assert resource != json.dumps("*") and '"*"' not in resource

    def test_the_plan_itself_cannot_be_updated_or_deleted_through_this_grant(self):
        built = build(tiers=(GOLD,))
        built.plans.grant_manage_keys(_role(built))
        for action, resource in _granted(built):
            if action == "apigateway:PATCH":
                assert "usageplans" not in resource, "PATCH on a plan could raise its quota"

    def test_the_grant_is_an_iam_grant_for_the_grantee_and_is_returned(self):
        built = build(tiers=(GOLD,))
        grant = built.plans.grant_manage_keys(_role(built))
        assert isinstance(grant, iam.Grant)
        assert grant.success

    def test_a_grantee_is_required(self):
        built = build(tiers=(GOLD,))
        with pytest.raises(ValueError, match="grantee"):
            built.plans.grant_manage_keys(None)

    def test_a_plan_added_for_another_api_does_not_appear(self):
        built = build(tiers=(GOLD,))
        other = apigw.RestApi(built.stack, "Other", cloud_watch_role=False)
        other.root.add_method("GET")
        other_plan = other.add_usage_plan("OtherPlan", throttle=apigw.ThrottleSettings(rate_limit=1, burst_limit=1))
        built.plans.grant_manage_keys(_role(built))
        assert not any(other_plan.node.default_child.logical_id in r for _, r in _granted(built))


# The log format helper
class TestKeyUsageLogFormat:
    def test_the_format_records_the_key_id_for_per_caller_usage(self):
        fmt = json.loads(key_usage_log_format().to_string())
        assert fmt["apiKeyId"] == "$context.identity.apiKeyId"
        assert {"requestId", "httpMethod", "resourcePath", "status"} <= set(fmt)

    def test_the_format_never_records_a_key_value_a_header_or_a_token(self):
        text = key_usage_log_format().to_string()
        assert "$context.identity.apiKey}" not in text and '"$context.identity.apiKey"' not in text
        for forbidden in ("x-api-key", "Authorization", "$input", "$context.authorizer.token"):
            assert forbidden.lower() not in text.lower()

    def test_logging_key_usage_puts_the_format_on_the_stage(self):
        built = build(tiers=(GOLD,))
        group = logs.LogGroup(built.stack, "AccessLog")
        built.plans.log_key_usage(apigw.LogGroupLogDestination(group))
        built.template().has_resource_properties(
            "AWS::ApiGateway::Stage", {"AccessLogSetting": {"DestinationArn": Match.any_value(), "Format": Match.string_like_regexp(r".*apiKeyId.*")}}
        )

    def test_a_destination_is_required(self):
        built = build(tiers=(GOLD,))
        with pytest.raises(ValueError, match="destination"):
            built.plans.log_key_usage(None)
