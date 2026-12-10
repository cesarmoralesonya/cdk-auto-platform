import json
import pathlib

import pytest
from aws_cdk import App, RemovalPolicy, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk.assertions import Template

from cdk_auto_platform.packages.split_key import SplitKey, SplitKeySpec

PACKAGE = pathlib.Path(__file__).resolve().parents[2] / "src/cdk_auto_platform/packages/split_key"
SIGN_ACTIONS = {"kms:Sign", "kms:GenerateMac"}
VERIFY_ACTIONS = {"kms:Verify", "kms:VerifyMac", "kms:GetPublicKey"}
ADMIN_PREFIXES = ("kms:Create", "kms:Put", "kms:Schedule", "kms:Disable", "kms:Update", "kms:*", "kms:Delete")


def new_stack() -> Stack:
    return Stack(App(), "S")


def role(stack: Stack, name: str) -> iam.Role:
    return iam.Role(stack, name, assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"))


def actions_of(template: Template, role_logical_prefix: str) -> set[str]:
    out: set[str] = set()
    for policy in template.find_resources("AWS::IAM::Policy").values():
        roles = json.dumps(policy["Properties"]["Roles"])
        if role_logical_prefix not in roles:
            continue
        for st in policy["Properties"]["PolicyDocument"]["Statement"]:
            acts = st["Action"] if isinstance(st["Action"], list) else [st["Action"]]
            out.update(acts)
    return out


# 1.1 the pinned CDK supports every spec in the allow list
@pytest.mark.parametrize("spec", list(SplitKeySpec))
def test_every_allowed_spec_is_supported_by_the_pinned_cdk(spec):
    stack = new_stack()
    SplitKey(stack, "K", spec=spec)
    Template.from_stack(stack).has_resource_properties("AWS::KMS::Key", {"KeySpec": spec.value})


def test_allow_list_covers_hmac_asymmetric_and_post_quantum():
    values = {s.value for s in SplitKeySpec}
    assert {"HMAC_256", "RSA_2048", "ECC_NIST_P256", "ML_DSA_65"} <= values
    assert "SYMMETRIC_DEFAULT" not in values


@pytest.mark.parametrize("spec", ["HMAC_256", "RSA_3072", "ML_DSA_44"])
def test_key_usage_follows_the_spec(spec):
    stack = new_stack()
    SplitKey(stack, "K", spec=SplitKeySpec(spec))
    usage = "GENERATE_VERIFY_MAC" if spec.startswith("HMAC") else "SIGN_VERIFY"
    Template.from_stack(stack).has_resource_properties("AWS::KMS::Key", {"KeyUsage": usage})


# Requirement: verify only grants cannot sign
@pytest.mark.parametrize("spec", [SplitKeySpec.HMAC_256, SplitKeySpec.ECC_NIST_P256])
def test_verifier_has_no_signing_or_mac_generation_action(spec):
    stack = new_stack()
    key = SplitKey(stack, "K", spec=spec)
    key.grant_verify(role(stack, "Verifier"))
    acts = actions_of(Template.from_stack(stack), "Verifier")
    assert acts
    assert not acts & SIGN_ACTIONS
    assert acts <= VERIFY_ACTIONS


@pytest.mark.parametrize("spec", [SplitKeySpec.HMAC_512, SplitKeySpec.RSA_2048])
def test_signer_has_the_signing_action_and_no_administration(spec):
    stack = new_stack()
    key = SplitKey(stack, "K", spec=spec)
    key.grant_sign(role(stack, "Signer"))
    acts = actions_of(Template.from_stack(stack), "Signer")
    expected = "kms:GenerateMac" if spec.value.startswith("HMAC") else "kms:Sign"
    assert expected in acts
    assert not any(a.startswith(ADMIN_PREFIXES) for a in acts)
    assert not acts & VERIFY_ACTIONS


def test_verifier_policy_is_scoped_to_the_key_arn():
    stack = new_stack()
    key = SplitKey(stack, "K", spec=SplitKeySpec.HMAC_256)
    key.grant_verify(role(stack, "Verifier"))
    for policy in Template.from_stack(stack).find_resources("AWS::IAM::Policy").values():
        for st in policy["Properties"]["PolicyDocument"]["Statement"]:
            assert st["Resource"] != "*"


# Tampering: the key policy carries no principal wide grant
def test_key_policy_only_delegates_to_the_account_and_grants_do_not_touch_it():
    stack = new_stack()
    key = SplitKey(stack, "K", spec=SplitKeySpec.HMAC_256)
    key.grant_sign(role(stack, "Signer"))
    key.grant_verify(role(stack, "Verifier"))
    props = next(iter(Template.from_stack(stack).find_resources("AWS::KMS::Key").values()))["Properties"]
    statements = props["KeyPolicy"]["Statement"]
    assert len(statements) == 1
    assert "*" != statements[0]["Principal"].get("AWS")
    assert "root" in json.dumps(statements[0]["Principal"])


# Requirement: the spec is allow listed
@pytest.mark.parametrize("bad", ["SYMMETRIC_DEFAULT", "SM2", "RSA_1024", "", None])
def test_unlisted_spec_raises_and_lists_the_valid_ones(bad):
    with pytest.raises(ValueError) as err:
        SplitKey(new_stack(), "K", spec=bad)
    for s in SplitKeySpec:
        assert s.value in str(err.value)


def test_cdk_key_spec_enum_of_a_symmetric_key_raises():
    with pytest.raises(ValueError):
        SplitKey(new_stack(), "K", spec=kms.KeySpec.SYMMETRIC_DEFAULT)


def test_string_spec_in_the_list_is_accepted():
    stack = new_stack()
    SplitKey(stack, "K", spec="HMAC_384")
    Template.from_stack(stack).has_resource_properties("AWS::KMS::Key", {"KeySpec": "HMAC_384"})


# Requirement: deletion is protected
def test_default_removal_policy_is_retain_with_the_longest_pending_window():
    stack = new_stack()
    SplitKey(stack, "K", spec=SplitKeySpec.HMAC_256)
    t = Template.from_stack(stack)
    t.has_resource("AWS::KMS::Key", {"DeletionPolicy": "Retain", "UpdateReplacePolicy": "Retain"})
    t.has_resource_properties("AWS::KMS::Key", {"PendingWindowInDays": 30})


def test_destroy_is_an_explicit_opt_in():
    stack = new_stack()
    SplitKey(stack, "K", spec=SplitKeySpec.HMAC_256, removal_policy=RemovalPolicy.DESTROY, pending_window_days=7)
    t = Template.from_stack(stack)
    t.has_resource("AWS::KMS::Key", {"DeletionPolicy": "Delete"})
    t.has_resource_properties("AWS::KMS::Key", {"PendingWindowInDays": 7})


@pytest.mark.parametrize("days", [0, 6, 31])
def test_pending_window_outside_the_kms_range_raises(days):
    with pytest.raises(ValueError):
        SplitKey(new_stack(), "K", spec=SplitKeySpec.HMAC_256, pending_window_days=days)


def test_no_alias_or_name_is_invented():
    stack = new_stack()
    SplitKey(stack, "K", spec=SplitKeySpec.HMAC_256)
    assert not Template.from_stack(stack).find_resources("AWS::KMS::Alias")
    stack2 = new_stack()
    SplitKey(stack2, "K", spec=SplitKeySpec.HMAC_256, alias="alias/acme/token-mac")
    Template.from_stack(stack2).has_resource_properties("AWS::KMS::Alias", {"AliasName": "alias/acme/token-mac"})


# 1.3 guard: the package carries no product string
@pytest.mark.parametrize("needle", ["iden-q", "idenq", "iden_q", "xtellaris", "ltzvf", "tx_platform", "quota_token"])
def test_package_carries_no_product_string(needle):
    for path in PACKAGE.rglob("*.py"):
        assert needle not in path.read_text().lower(), f"{needle} in {path}"
