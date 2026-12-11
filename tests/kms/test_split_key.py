import json
import pathlib

import pytest
from aws_cdk import App, RemovalPolicy, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk.assertions import Template
from constructs import Construct

from cdk_auto_platform.packages.split_key import SplitKey, SplitKeyConstructPath, SplitKeySpec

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


# Requirement: a deployed key keeps its logical ids
DEFAULT_ML_DSA_TEMPLATE = {
    "KKey82102253": {
        "Type": "AWS::KMS::Key",
        "DeletionPolicy": "Retain",
        "UpdateReplacePolicy": "Retain",
        "Properties": {
            "Description": "d",
            "EnableKeyRotation": False,
            "KeyPolicy": {
                "Statement": [
                    {
                        "Action": "kms:*",
                        "Effect": "Allow",
                        "Principal": {
                            "AWS": {
                                "Fn::Join": [
                                    "",
                                    ["arn:", {"Ref": "AWS::Partition"}, ":iam::", {"Ref": "AWS::AccountId"}, ":root"],
                                ]
                            }
                        },
                        "Resource": "*",
                    }
                ],
                "Version": "2012-10-17",
            },
            "KeySpec": "ML_DSA_44",
            "KeyUsage": "SIGN_VERIFY",
            "PendingWindowInDays": 30,
        },
    },
    "KKeyAlias2D1CA3B9": {
        "Type": "AWS::KMS::Alias",
        "Properties": {"AliasName": "alias/a/b", "TargetKeyId": {"Fn::GetAtt": ["KKey82102253", "Arn"]}},
    },
}


def resources(stack: Stack) -> dict:
    return Template.from_stack(stack).to_json()["Resources"]


def test_default_template_is_exactly_the_2_3_0_one():
    stack = new_stack()
    SplitKey(stack, "K", spec="ML_DSA_44", alias="alias/a/b", description="d")
    assert resources(stack) == DEFAULT_ML_DSA_TEMPLATE


def test_ids_are_pinned_and_the_alias_keeps_its_name():
    stack = new_stack()
    SplitKey(
        stack,
        "K",
        spec="HMAC_256",
        alias="alias/a/b",
        logical_id="AccessTokenMacKey2FDD4E35",
        alias_logical_id="AccessTokenMacKeyAliasC9328771",
    )
    res = resources(stack)
    assert set(res) == {"AccessTokenMacKey2FDD4E35", "AccessTokenMacKeyAliasC9328771"}
    assert res["AccessTokenMacKeyAliasC9328771"]["Properties"]["AliasName"] == "alias/a/b"
    assert res["AccessTokenMacKeyAliasC9328771"]["Properties"]["TargetKeyId"] == {
        "Fn::GetAtt": ["AccessTokenMacKey2FDD4E35", "Arn"]
    }


def test_only_the_key_id_pinned_leaves_the_alias_id_alone():
    stack = new_stack()
    SplitKey(stack, "K", spec="HMAC_256", alias="alias/a/b", logical_id="Pinned")
    assert set(resources(stack)) == {"Pinned", "KKeyAlias2D1CA3B9"}


def test_grants_reference_the_pinned_id():
    stack = new_stack()
    key = SplitKey(stack, "K", spec="HMAC_256", logical_id="Pinned")
    key.grant_verify(role(stack, "Verifier"))
    assert '"Pinned"' in json.dumps(resources(stack))


@pytest.mark.parametrize("argument", ["logical_id", "alias_logical_id"])
@pytest.mark.parametrize("bad", ["", "has-dash", "has space", "under_score", "ñandú", "a.b"])
def test_an_unusable_logical_id_raises_naming_the_argument(argument, bad):
    with pytest.raises(ValueError) as err:
        SplitKey(new_stack(), "K", spec="HMAC_256", alias="alias/a/b", **{argument: bad})
    assert argument in str(err.value)
    assert "letters and digits" in str(err.value)


@pytest.mark.parametrize("argument", ["logical_id", "alias_logical_id"])
def test_a_logical_id_of_255_characters_is_accepted_and_256_is_refused(argument):
    SplitKey(new_stack(), "K", spec="HMAC_256", alias="alias/a/b", **{argument: "A" * 255})
    with pytest.raises(ValueError, match="at most 255"):
        SplitKey(new_stack(), "K", spec="HMAC_256", alias="alias/a/b", **{argument: "A" * 256})


@pytest.mark.parametrize("bad", [123, b"Id", ["Id"]])
def test_a_non_string_logical_id_raises_value_error_not_type_error(bad):
    with pytest.raises(ValueError, match="logical_id"):
        SplitKey(new_stack(), "K", spec="HMAC_256", logical_id=bad)


def test_a_leading_digit_logical_id_is_accepted():
    # CloudFormation only requires alphanumeric logical ids, so a leading digit is valid
    stack = new_stack()
    SplitKey(stack, "K", spec="HMAC_256", logical_id="1abc")
    assert "1abc" in resources(stack)


def test_a_trailing_newline_logical_id_is_refused():
    with pytest.raises(ValueError, match="logical_id"):
        SplitKey(new_stack(), "K", spec="HMAC_256", logical_id="Id\n")


def test_alias_logical_id_equal_to_logical_id_is_refused_loudly_by_cdk_at_synth():
    stack = new_stack()
    SplitKey(stack, "K", spec="HMAC_256", alias="alias/a/b", logical_id="Same", alias_logical_id="Same")
    with pytest.raises(Exception, match="Same"):
        Template.from_stack(stack)


def test_alias_logical_id_without_an_alias_raises():
    with pytest.raises(ValueError) as err:
        SplitKey(new_stack(), "K", spec="HMAC_256", alias_logical_id="AliasId")
    assert "alias_logical_id" in str(err.value)
    assert "alias" in str(err.value)


# Requirement: key properties can be omitted
@pytest.mark.parametrize(
    "kwargs,rotation,window",
    [
        ({"enable_key_rotation": None, "pending_window_days": None}, None, None),
        ({"enable_key_rotation": None}, None, 30),
        ({"pending_window_days": None}, False, None),
        ({}, False, 30),
    ],
)
def test_none_omits_each_property_independently_and_defaults_stay(kwargs, rotation, window):
    stack = new_stack()
    SplitKey(stack, "K", spec="HMAC_256", **kwargs)
    props = next(iter(Template.from_stack(stack).find_resources("AWS::KMS::Key").values()))["Properties"]
    assert props.get("EnableKeyRotation") == rotation
    assert props.get("PendingWindowInDays") == window


@pytest.mark.parametrize("days", [0, 6, 31, -1])
def test_a_window_out_of_range_is_still_refused_with_other_options_set(days):
    with pytest.raises(ValueError):
        SplitKey(new_stack(), "K", spec="HMAC_256", enable_key_rotation=None, pending_window_days=days)


# Requirement: verify can exclude the public key
@pytest.mark.parametrize(
    "spec,kwargs,expected",
    [
        ("ML_DSA_44", {"include_public_key": False}, {"kms:Verify"}),
        ("ML_DSA_44", {}, {"kms:Verify", "kms:GetPublicKey"}),
        ("HMAC_256", {"include_public_key": True}, {"kms:VerifyMac"}),
        ("HMAC_256", {"include_public_key": False}, {"kms:VerifyMac"}),
    ],
)
def test_verify_actions_follow_include_public_key(spec, kwargs, expected):
    stack = new_stack()
    SplitKey(stack, "K", spec=spec).grant_verify(role(stack, "Verifier"), **kwargs)
    assert actions_of(Template.from_stack(stack), "Verifier") == expected


# Requirement: a deployed key can be reproduced exactly
@pytest.mark.parametrize(
    "spec,key_id,alias_id",
    [
        ("HMAC_256", "AccessTokenMacKey2FDD4E35", "AccessTokenMacKeyAliasC9328771"),
        ("ML_DSA_44", "QuotaSigningKey5A1B2C3D", "QuotaSigningKeyAlias7E8F9A0B"),
    ],
)
def test_the_full_option_set_equals_a_hand_built_key(spec, key_id, alias_id):
    alias = "alias/acme/deployed"
    mine = new_stack()
    SplitKey(
        mine,
        "Whatever",
        spec=spec,
        alias=alias,
        description="deployed key",
        removal_policy=RemovalPolicy.RETAIN,
        logical_id=key_id,
        alias_logical_id=alias_id,
        enable_key_rotation=None,
        pending_window_days=None,
    )
    hand_stack = new_stack()
    hand = kms.Key(
        hand_stack,
        "Hand",
        key_spec=kms.KeySpec(spec),
        key_usage=kms.KeyUsage.GENERATE_VERIFY_MAC if spec.startswith("HMAC") else kms.KeyUsage.SIGN_VERIFY,
        alias=alias,
        description="deployed key",
        removal_policy=RemovalPolicy.RETAIN,
    )
    hand.node.default_child.override_logical_id(key_id)
    hand.node.find_child("Alias").node.default_child.override_logical_id(alias_id)
    assert resources(mine) == resources(hand_stack)


# Requirement: the construct path can be restored (split-key-construct-path)
PATH_CONTEXT = {"aws:cdk:enable-path-metadata": True}
HAND_BUILT = "hand_built"


def pathed_stack() -> Stack:
    return Stack(App(context=PATH_CONTEXT), "S")


def paths_of(stack: Stack) -> dict:
    return {lid: r.get("Metadata", {}).get("aws:cdk:path") for lid, r in resources(stack).items()}


def test_default_keeps_the_2_4_0_paths_and_ids_byte_for_byte():
    stack = pathed_stack()
    SplitKey(stack, "K", spec="ML_DSA_44", alias="alias/a/b", description="d")
    expected = json.loads(json.dumps(DEFAULT_ML_DSA_TEMPLATE))
    expected["KKey82102253"]["Metadata"] = {"aws:cdk:path": "S/K/Key/Resource"}
    expected["KKeyAlias2D1CA3B9"]["Metadata"] = {"aws:cdk:path": "S/K/Key/Alias/Resource"}
    assert resources(stack) == expected


def test_nested_named_explicitly_equals_the_default():
    default, explicit = pathed_stack(), pathed_stack()
    SplitKey(default, "K", spec="HMAC_256", alias="alias/a/b")
    SplitKey(explicit, "K", spec="HMAC_256", alias="alias/a/b", construct_path="nested")
    assert resources(default) == resources(explicit)


def test_hand_built_restores_both_paths():
    stack = pathed_stack()
    SplitKey(stack, "K", spec="HMAC_256", alias="alias/a/b", construct_path=HAND_BUILT)
    assert paths_of(stack) == {"KKey82102253": "S/K/Resource", "KKeyAlias2D1CA3B9": "S/K/Alias/Resource"}


def test_hand_built_accepts_the_enum_and_a_key_without_alias():
    stack = pathed_stack()
    SplitKey(stack, "K", spec="HMAC_256", construct_path=SplitKeyConstructPath.HAND_BUILT)
    assert list(paths_of(stack).values()) == ["S/K/Resource"]


def test_hand_built_path_follows_the_scope():
    outer = pathed_stack()
    SplitKey(Construct(outer, "Tier"), "K", spec="HMAC_256", alias="alias/a/b", construct_path=HAND_BUILT)
    assert set(paths_of(outer).values()) == {"S/Tier/K/Resource", "S/Tier/K/Alias/Resource"}


@pytest.mark.parametrize("pins", [{}, {"logical_id": "KeyId1", "alias_logical_id": "AliasId1"}])
def test_logical_ids_are_the_same_with_and_without_the_option(pins):
    plain, flat = pathed_stack(), pathed_stack()
    SplitKey(plain, "K", spec="HMAC_256", alias="alias/a/b", **pins)
    SplitKey(flat, "K", spec="HMAC_256", alias="alias/a/b", construct_path=HAND_BUILT, **pins)
    assert set(resources(plain)) == set(resources(flat))


def test_only_the_path_metadata_differs_with_the_option():
    plain, flat = pathed_stack(), pathed_stack()
    SplitKey(plain, "K", spec="ML_DSA_44", alias="alias/a/b", description="d")
    SplitKey(flat, "K", spec="ML_DSA_44", alias="alias/a/b", description="d", construct_path=HAND_BUILT)
    stripped = {lid: {k: v for k, v in r.items() if k != "Metadata"} for lid, r in resources(flat).items()}
    assert stripped == {lid: {k: v for k, v in r.items() if k != "Metadata"} for lid, r in resources(plain).items()}


def test_the_option_adds_no_metadata_when_path_metadata_is_off():
    plain, flat = new_stack(), new_stack()
    SplitKey(plain, "K", spec="HMAC_256", alias="alias/a/b")
    SplitKey(flat, "K", spec="HMAC_256", alias="alias/a/b", construct_path=HAND_BUILT)
    assert resources(plain) == resources(flat)
    assert all("Metadata" not in r for r in resources(flat).values())


@pytest.mark.parametrize("bad", ["flat", "Nested", "", " hand_built", None, 1, True])
def test_an_unknown_construct_path_raises_and_says_what_to_pass(bad):
    with pytest.raises(ValueError) as err:
        SplitKey(new_stack(), "K", spec="HMAC_256", construct_path=bad)
    assert "construct_path" in str(err.value)
    assert "nested" in str(err.value) and "hand_built" in str(err.value)


def _collider(parent: Construct, name: str) -> None:
    kms.CfnKey(parent, name, key_policy={"Statement": [], "Version": "2012-10-17"})


def test_a_child_that_takes_the_key_path_is_refused_at_synth():
    stack = pathed_stack()
    key = SplitKey(stack, "K", spec="HMAC_256", construct_path=HAND_BUILT)
    _collider(key, "Resource")
    with pytest.raises(Exception, match="S/K/Resource") as err:
        Template.from_stack(stack)
    assert "nested" in str(err.value)


def test_a_child_that_takes_the_alias_path_is_refused_at_synth():
    stack = pathed_stack()
    key = SplitKey(stack, "K", spec="HMAC_256", alias="alias/a/b", construct_path=HAND_BUILT)
    _collider(Construct(key, "Alias"), "Resource")
    with pytest.raises(Exception, match="S/K/Alias/Resource"):
        Template.from_stack(stack)


def test_the_same_children_are_accepted_with_the_default_path():
    stack = pathed_stack()
    key = SplitKey(stack, "K", spec="HMAC_256", alias="alias/a/b")
    _collider(key, "Resource")
    _collider(Construct(key, "Alias"), "Resource")
    paths = set(paths_of(stack).values())
    assert {"S/K/Resource", "S/K/Alias/Resource", "S/K/Key/Resource", "S/K/Key/Alias/Resource"} == paths


def test_two_hand_built_keys_in_different_scopes_do_not_collide():
    stack = pathed_stack()
    SplitKey(Construct(stack, "A"), "K", spec="HMAC_256", alias="alias/a", construct_path=HAND_BUILT)
    SplitKey(Construct(stack, "B"), "K", spec="HMAC_256", alias="alias/b", construct_path=HAND_BUILT)
    assert len(set(paths_of(stack).values())) == 4


@pytest.mark.parametrize(
    "spec,key_id,alias_id",
    [
        ("HMAC_256", "AccessTokenMacKey2FDD4E35", "AccessTokenMacKeyAliasC9328771"),
        ("ML_DSA_44", "QuotaSigningKey5A1B2C3D", "QuotaSigningKeyAlias7E8F9A0B"),
    ],
)
def test_metadata_and_properties_equal_a_hand_built_key_of_the_same_id(spec, key_id, alias_id):
    mine, hand_stack = pathed_stack(), pathed_stack()
    SplitKey(
        mine,
        "Deployed",
        spec=spec,
        alias="alias/acme/deployed",
        description="deployed key",
        logical_id=key_id,
        alias_logical_id=alias_id,
        enable_key_rotation=None,
        pending_window_days=None,
        construct_path=HAND_BUILT,
    )
    hand = kms.Key(
        hand_stack,
        "Deployed",
        key_spec=kms.KeySpec(spec),
        key_usage=kms.KeyUsage.GENERATE_VERIFY_MAC if spec.startswith("HMAC") else kms.KeyUsage.SIGN_VERIFY,
        alias="alias/acme/deployed",
        description="deployed key",
        removal_policy=RemovalPolicy.RETAIN,
    )
    hand.node.default_child.override_logical_id(key_id)
    hand.node.find_child("Alias").node.default_child.override_logical_id(alias_id)
    assert resources(mine) == resources(hand_stack)
    assert paths_of(mine) == {key_id: "S/Deployed/Resource", alias_id: "S/Deployed/Alias/Resource"}


def test_grants_are_identical_with_and_without_the_option():
    def policies(**kwargs):
        stack = pathed_stack()
        key = SplitKey(stack, "K", spec="ML_DSA_44", **kwargs)
        key.grant_sign(role(stack, "Signer"))
        key.grant_verify(role(stack, "Verifier"))
        key.grant_verify(role(stack, "Narrow"), include_public_key=False)
        return {
            lid: r["Properties"]["PolicyDocument"]
            for lid, r in Template.from_stack(stack).find_resources("AWS::IAM::Policy").items()
        }

    assert policies() == policies(construct_path=HAND_BUILT)


def test_verify_without_public_key_has_no_get_public_key_with_the_option():
    stack = pathed_stack()
    key = SplitKey(stack, "K", spec="ML_DSA_44", construct_path=HAND_BUILT)
    key.grant_verify(role(stack, "Narrow"), include_public_key=False)
    assert actions_of(Template.from_stack(stack), "Narrow") == {"kms:Verify"}
    assert "kms:GetPublicKey" not in json.dumps(resources(stack))


# Requirement: sign and verify can be granted to one principal as one statement
def statements_of(template: Template, role_logical_prefix: str) -> list[dict]:
    out = []
    for policy in template.find_resources("AWS::IAM::Policy").values():
        if role_logical_prefix in json.dumps(policy["Properties"]["Roles"]):
            out.extend(policy["Properties"]["PolicyDocument"]["Statement"])
    return out


def as_list(value) -> list:
    return value if isinstance(value, list) else [value]


@pytest.mark.parametrize(
    "spec,expected",
    [
        ("ML_DSA_44", ["kms:Sign", "kms:Verify"]),
        ("RSA_2048", ["kms:Sign", "kms:Verify"]),
        ("HMAC_256", ["kms:GenerateMac", "kms:VerifyMac"]),
    ],
)
def test_combined_grant_is_one_statement_with_exactly_the_two_actions(spec, expected):
    stack = new_stack()
    SplitKey(stack, "K", spec=spec).grant_sign_and_verify(role(stack, "Both"))
    statements = statements_of(Template.from_stack(stack), "Both")
    assert len(statements) == 1
    assert as_list(statements[0]["Action"]) == expected
    assert statements[0]["Effect"] == "Allow"
    assert statements[0]["Resource"] != "*"


def test_combined_grant_equals_the_grant_of_the_underlying_key():
    mine, theirs = new_stack(), new_stack()
    SplitKey(mine, "K", spec="ML_DSA_44", logical_id="SameId").grant_sign_and_verify(role(mine, "Both"))
    hand = kms.Key(theirs, "Hand", key_spec=kms.KeySpec.ML_DSA_44, key_usage=kms.KeyUsage.SIGN_VERIFY)
    hand.node.default_child.override_logical_id("SameId")
    hand.grant(role(theirs, "Both"), "kms:Sign", "kms:Verify")
    assert statements_of(Template.from_stack(mine), "Both") == statements_of(Template.from_stack(theirs), "Both")


def test_combined_grant_adds_no_public_key_unless_asked_and_stays_one_statement():
    stack = new_stack()
    key = SplitKey(stack, "K", spec="ML_DSA_44")
    key.grant_sign_and_verify(role(stack, "Plain"))
    key.grant_sign_and_verify(role(stack, "Asked"), include_public_key=True)
    t = Template.from_stack(stack)
    assert "kms:GetPublicKey" not in actions_of(t, "Plain")
    assert actions_of(t, "Asked") == {"kms:Sign", "kms:Verify", "kms:GetPublicKey"}
    assert len(statements_of(t, "Asked")) == 1


@pytest.mark.parametrize("bad", [1, "yes", None])
def test_combined_grant_refuses_a_non_boolean_public_key_flag(bad):
    stack = new_stack()
    with pytest.raises(ValueError, match="include_public_key"):
        SplitKey(stack, "K", spec="ML_DSA_44").grant_sign_and_verify(role(stack, "R"), include_public_key=bad)


def test_combined_grant_refuses_a_public_key_on_a_mac_key():
    stack = new_stack()
    with pytest.raises(ValueError, match="HMAC"):
        SplitKey(stack, "K", spec="HMAC_256").grant_sign_and_verify(role(stack, "R"), include_public_key=True)


def test_separate_grants_render_as_they_did_in_2_4_0():
    stack = new_stack()
    key = SplitKey(stack, "K", spec="ML_DSA_44")
    key.grant_sign(role(stack, "Signer"))
    key.grant_verify(role(stack, "Verifier"))
    key.grant_verify(role(stack, "Narrow"), include_public_key=False)
    t = Template.from_stack(stack)
    assert [as_list(s["Action"]) for s in statements_of(t, "Signer")] == [["kms:Sign"]]
    assert [as_list(s["Action"]) for s in statements_of(t, "Verifier")] == [["kms:Verify", "kms:GetPublicKey"]]
    assert [as_list(s["Action"]) for s in statements_of(t, "Narrow")] == [["kms:Verify"]]


def test_calling_the_combined_grant_leaves_other_principals_untouched():
    def render(with_combined: bool):
        stack = new_stack()
        key = SplitKey(stack, "K", spec="ML_DSA_44")
        key.grant_sign(role(stack, "Signer"))
        key.grant_verify(role(stack, "Narrow"), include_public_key=False)
        if with_combined:
            key.grant_sign_and_verify(role(stack, "Both"))
        t = Template.from_stack(stack)
        return statements_of(t, "Signer"), statements_of(t, "Narrow")

    assert render(False) == render(True)


@pytest.mark.parametrize(
    "verify_kwargs,expected",
    [({"include_public_key": False}, {"kms:Sign", "kms:Verify"}), ({}, {"kms:Sign", "kms:Verify", "kms:GetPublicKey"})],
)
def test_combined_plus_separate_verify_never_widens_beyond_what_was_asked(verify_kwargs, expected):
    stack = new_stack()
    key = SplitKey(stack, "K", spec="ML_DSA_44")
    both = role(stack, "Both")
    key.grant_sign_and_verify(both)
    key.grant_verify(both, **verify_kwargs)
    statements = statements_of(Template.from_stack(stack), "Both")
    effective = set()
    for st in statements:
        acts = as_list(st["Action"])
        assert len(acts) == len(set(acts)), "an action repeats inside one statement"
        effective |= set(acts)
    assert effective == expected


def test_the_combined_grant_does_not_change_the_default_template():
    stack = new_stack()
    SplitKey(stack, "K", spec="ML_DSA_44", alias="alias/a/b", description="d")
    assert resources(stack) == DEFAULT_ML_DSA_TEMPLATE
