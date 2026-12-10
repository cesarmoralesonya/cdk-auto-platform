from __future__ import annotations

import re
from enum import Enum
from typing import Optional

from aws_cdk import Duration, RemovalPolicy
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from constructs import Construct


class SplitKeySpec(str, Enum):
    """Key specs a SplitKey accepts. Anything else raises at synth."""

    HMAC_224 = "HMAC_224"
    HMAC_256 = "HMAC_256"
    HMAC_384 = "HMAC_384"
    HMAC_512 = "HMAC_512"
    RSA_2048 = "RSA_2048"
    RSA_3072 = "RSA_3072"
    RSA_4096 = "RSA_4096"
    ECC_NIST_P256 = "ECC_NIST_P256"
    ECC_NIST_P384 = "ECC_NIST_P384"
    ECC_NIST_P521 = "ECC_NIST_P521"
    ECC_SECG_P256K1 = "ECC_SECG_P256K1"
    ECC_NIST_EDWARDS25519 = "ECC_NIST_EDWARDS25519"
    ML_DSA_44 = "ML_DSA_44"
    ML_DSA_65 = "ML_DSA_65"
    ML_DSA_87 = "ML_DSA_87"

    @property
    def is_mac(self) -> bool:
        return self.value.startswith("HMAC_")


_MIN_PENDING_DAYS = 7
_MAX_PENDING_DAYS = 30
_LOGICAL_ID = re.compile(r"[A-Za-z0-9]+")
_MAX_LOGICAL_ID_LENGTH = 255  # CloudFormation rejects a longer logical id at deploy


def _check_logical_id(argument: str, value: Optional[str]) -> None:
    if value is None:
        return
    if not isinstance(value, str) or len(value) > _MAX_LOGICAL_ID_LENGTH or not _LOGICAL_ID.fullmatch(value):
        raise ValueError(
            f"SplitKey {argument} must be a non-empty string of at most {_MAX_LOGICAL_ID_LENGTH} letters and digits "
            f"(what CloudFormation accepts), got {value!r}."
        )


def _coerce_spec(spec: object) -> SplitKeySpec:
    valid = ", ".join(s.value for s in SplitKeySpec)
    raw = getattr(spec, "value", spec)  # accepts the CDK KeySpec enum too
    if isinstance(raw, str):
        try:
            return SplitKeySpec(raw)
        except ValueError:
            pass
    raise ValueError(f"SplitKey spec {raw!r} is not allowed. Valid specs: {valid}.")


class SplitKey(Construct):
    """A KMS key whose signing and verifying actions are granted separately.

    The key policy is the CDK default (it delegates to IAM for the account) and the grants attach identity
    policies only, so a verifier never receives a signing action. Grants work for principals of the key's own
    account; a cross account grantee needs its own key policy statement, which this construct does not add.

    To take over a key that is already deployed, pin its logical ids with ``logical_id`` and ``alias_logical_id`` and
    pass ``None`` for ``enable_key_rotation`` and ``pending_window_days`` when the deployed template has neither. A
    logical id must be unique in the stack; the construct sees only its own subtree and does not check that.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        spec: SplitKeySpec | str,
        alias: Optional[str] = None,
        description: Optional[str] = None,
        removal_policy: RemovalPolicy = RemovalPolicy.RETAIN,
        pending_window_days: Optional[int] = _MAX_PENDING_DAYS,
        enable_key_rotation: Optional[bool] = False,
        logical_id: Optional[str] = None,
        alias_logical_id: Optional[str] = None,
    ) -> None:
        super().__init__(scope, construct_id)
        key_spec = _coerce_spec(spec)
        _check_logical_id("logical_id", logical_id)
        _check_logical_id("alias_logical_id", alias_logical_id)
        if alias_logical_id is not None and not alias:
            raise ValueError("SplitKey alias_logical_id needs an alias: pass alias or drop alias_logical_id.")
        if pending_window_days is not None and not _MIN_PENDING_DAYS <= pending_window_days <= _MAX_PENDING_DAYS:
            raise ValueError(
                f"pending_window_days must be between {_MIN_PENDING_DAYS} and {_MAX_PENDING_DAYS}, "
                f"got {pending_window_days}."
            )
        self.spec = key_spec
        self.key = kms.Key(
            self,
            "Key",
            key_spec=kms.KeySpec(key_spec.value),
            key_usage=kms.KeyUsage.GENERATE_VERIFY_MAC if key_spec.is_mac else kms.KeyUsage.SIGN_VERIFY,
            alias=alias,
            description=description,
            removal_policy=removal_policy,
            pending_window=None if pending_window_days is None else Duration.days(pending_window_days),
            enable_key_rotation=enable_key_rotation,  # False by default: KMS rotates symmetric encryption keys only
        )
        if logical_id is not None:
            self.key.node.default_child.override_logical_id(logical_id)  # type: ignore[union-attr]
        if alias_logical_id is not None:
            alias_resource = self.key.node.find_child("Alias").node.default_child
            alias_resource.override_logical_id(alias_logical_id)  # type: ignore[union-attr]

    @property
    def key_arn(self) -> str:
        return self.key.key_arn

    def grant_sign(self, grantee: iam.IGrantable) -> iam.Grant:
        action = "kms:GenerateMac" if self.spec.is_mac else "kms:Sign"
        return iam.Grant.add_to_principal(grantee=grantee, actions=[action], resource_arns=[self.key.key_arn])

    def grant_verify(self, grantee: iam.IGrantable, *, include_public_key: bool = True) -> iam.Grant:
        """Grant the verify half; ``include_public_key=False`` omits ``kms:GetPublicKey`` (a MAC key is unaffected)."""
        if self.spec.is_mac:
            actions = ["kms:VerifyMac"]
        else:
            actions = ["kms:Verify", "kms:GetPublicKey"] if include_public_key else ["kms:Verify"]
        return iam.Grant.add_to_principal(grantee=grantee, actions=actions, resource_arns=[self.key.key_arn])
