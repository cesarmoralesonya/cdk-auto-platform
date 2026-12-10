from __future__ import annotations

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
        pending_window_days: int = _MAX_PENDING_DAYS,
    ) -> None:
        super().__init__(scope, construct_id)
        key_spec = _coerce_spec(spec)
        if not _MIN_PENDING_DAYS <= pending_window_days <= _MAX_PENDING_DAYS:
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
            pending_window=Duration.days(pending_window_days),
            enable_key_rotation=False,  # KMS rotates symmetric encryption keys only
        )

    @property
    def key_arn(self) -> str:
        return self.key.key_arn

    def grant_sign(self, grantee: iam.IGrantable) -> iam.Grant:
        action = "kms:GenerateMac" if self.spec.is_mac else "kms:Sign"
        return iam.Grant.add_to_principal(grantee=grantee, actions=[action], resource_arns=[self.key.key_arn])

    def grant_verify(self, grantee: iam.IGrantable) -> iam.Grant:
        actions = ["kms:VerifyMac"] if self.spec.is_mac else ["kms:Verify", "kms:GetPublicKey"]
        return iam.Grant.add_to_principal(grantee=grantee, actions=actions, resource_arns=[self.key.key_arn])
