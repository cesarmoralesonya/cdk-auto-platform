# Split key construct

`cdk_auto_platform.packages.split_key.SplitKey` creates one KMS key and grants its two halves to different
principals: a signer (`kms:Sign` or `kms:GenerateMac`) and a verifier (`kms:Verify` and `kms:GetPublicKey`, or
`kms:VerifyMac`). The key material never leaves KMS, so no runtime holds it.

```python
from aws_cdk import RemovalPolicy
from cdk_auto_platform.packages.split_key import SplitKey, SplitKeySpec

key = SplitKey(self, "TokenKey", spec=SplitKeySpec.HMAC_256, alias="alias/acme/token-mac")
key.grant_sign(minter_role)      # the only way to receive a signing action
key.grant_verify(checker_role)   # never receives a signing action
```

A principal that must hold both halves (for example a service that mints and checks its own tokens) is granted with
`key.grant_sign_and_verify(role)`: one statement with exactly `kms:Sign` and `kms:Verify` (`kms:GenerateMac` and
`kms:VerifyMac` on HMAC). It is explicit so every holder of both halves can be found by searching for the method.
`include_public_key=True` adds `kms:GetPublicKey` to that statement; it is refused on an HMAC key. Calling it and
`grant_verify` for the same principal never widens the set but repeats the verify action in two statements, so use one.
Separate custody stays the default.

Names, aliases and accounts are always parameters; the construct has no product default.

## Rules

| Rule | Behaviour |
|---|---|
| Spec allow list | `HMAC_224/256/384/512`, `RSA_2048/3072/4096`, `ECC_NIST_P256/P384/P521`, `ECC_SECG_P256K1`, `ECC_NIST_EDWARDS25519`, `ML_DSA_44/65/87`. Anything else raises `ValueError` listing them. |
| Key usage | `GENERATE_VERIFY_MAC` for HMAC, `SIGN_VERIFY` otherwise. |
| Key policy | The CDK default: the account root delegates to IAM. Grants attach identity policies only and never edit the key policy, so they work for principals of the key's own account. A cross account grantee needs its own key policy statement. |
| Removal | `RETAIN` by default. Deleting a signing key invalidates every token it signed; `removal_policy=RemovalPolicy.DESTROY` is an explicit opt in. |
| Deletion window | `pending_window_days` defaults to 30 (the KMS maximum); 7 to 30 accepted; `None` omits `PendingWindowInDays`. |
| Automatic rotation | `enable_key_rotation` defaults to `False` (KMS does not rotate HMAC or asymmetric keys); `None` omits `EnableKeyRotation`. |
| Construct path | `construct_path` defaults to `"nested"` (2.4.0 paths); `"hand_built"` reports `<id>/Resource` and `<id>/Alias/Resource`. Metadata only. |
| Public key | `grant_verify(role, include_public_key=False)` grants `kms:Verify` without `kms:GetPublicKey`. The default is `True`. No effect on an HMAC key (`kms:VerifyMac` only). |

## Adopting a key that is already deployed

A new logical id on a KMS key is a replacement: the old key is retained, an empty one is created and everything signed
by the old key stops verifying. To take over a deployed key, reproduce its template exactly:

```python
SplitKey(
    self, "AccessTokenMacKey", spec=SplitKeySpec.HMAC_256, alias="alias/acme/token-mac",
    description="Access token MAC key",
    logical_id="AccessTokenMacKey2FDD4E35",           # the deployed key resource id
    alias_logical_id="AccessTokenMacKeyAliasC9328771",  # the deployed alias resource id
    enable_key_rotation=None,   # the deployed template has no EnableKeyRotation
    pending_window_days=None,   # nor PendingWindowInDays
)
```

- `logical_id` and `alias_logical_id` must be non-empty strings of letters and digits, at most 255 characters (the CloudFormation limit), or synth raises `ValueError`.
  `alias_logical_id` needs an `alias`. Without them the ids are those of 2.3.0 (the key is a child named `Key`).
- **Uniqueness is yours.** The construct sees only its own subtree, so it cannot detect two resources in one stack
  with the same logical id. Check the deployed ids against your other resources.
- Every argument defaults to the 2.3.0 behaviour, so a template synthesised without them does not change.
- **Construct path.** A hand built `kms.Key(scope, id)` reports `aws:cdk:path` `<id>/Resource` and `<id>/Alias/Resource`;
  `SplitKey` reports `<id>/Key/Resource` and `<id>/Key/Alias/Resource`. A gate that compares synthesised templates sees
  that as a difference. Pass `construct_path="hand_built"` (or `SplitKeyConstructPath.HAND_BUILT`) to report the
  hand built paths. It rewrites that metadata only: logical ids, properties and grants are unchanged, so it goes with
  the two pins above, not instead of them. The default `"nested"` is the 2.4.0 output. Any other value raises
  `ValueError`. With `"hand_built"`, a child of the `SplitKey` named `Resource`, or `Alias/Resource`, makes synth fail:
  rename it or use `"nested"`. `Metadata.aws:cdk:path` appears only when path metadata is enabled (`cdk synth` does by
  default; `Template.from_stack` needs the context `aws:cdk:enable-path-metadata`).
- Compare `cdk diff` against the deployed stack before deploying; a key resource must show no replacement.

## Rotation (manual, not automated here)

1. Create a second `SplitKey` with a new construct id and alias.
2. Grant sign on the new key and keep verify on both keys for as long as tokens signed by the old key live.
3. Switch the minter to the new key, wait out the longest token lifetime, then remove the verify grant on the old key.
4. Remove the old key by changing its removal policy deliberately, then deleting it; KMS applies the pending window.

Tokens must carry a key identifier so the verifier can pick the key during the overlap.

## Audit

Every `Sign`, `Verify`, `GenerateMac` and `VerifyMac` call is recorded by CloudTrail. The construct adds no logging.

## Cost

Read on 2026-12-10 from the public AWS pricing file for KMS (`b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/kms`),
region EU (Ireland), USD. Rates differ by region; check yours before relying on them.

| Item | Rate | Status |
|---|---|---|
| Each KMS key (HMAC, asymmetric, any type) | $1.00 per month, prorated hourly | verified |
| Standard API request | $0.03 per 10,000 | verified |
| Asymmetric requests on RSA_2048 keys | $0.03 per 10,000 | verified |
| Asymmetric requests on other specs (RSA 3072/4096, ECC) | $0.15 per 10,000 | verified |
| `GenerateMac` and `VerifyMac` on HMAC keys | no dedicated line in the file | not verified |
| `Sign` and `Verify` on ML_DSA keys | no dedicated line in the file | not verified |

Example, 1 million verifications per month on `RSA_2048`: $1.00 + 100 x $0.03 = $4.00. The same on `ECC_NIST_P256`:
$1.00 + 100 x $0.15 = $16.00. Check the not verified rows on the pricing page before choosing HMAC or ML_DSA for volume.

## IAM simulation (the owner runs these)

Replace the placeholders. Both calls need an identity that can call `iam:SimulatePrincipalPolicy`. The verifier must
return `implicitDeny` for the signing actions and `allowed` for the verify ones; the signer the reverse.

```bash
KEY_ARN=<key arn>
aws iam simulate-principal-policy --policy-source-arn <verifier role arn> --resource-arns "$KEY_ARN" \
  --action-names kms:Sign kms:GenerateMac kms:Verify kms:VerifyMac kms:GetPublicKey \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table

aws iam simulate-principal-policy --policy-source-arn <signer role arn> --resource-arns "$KEY_ARN" \
  --action-names kms:Sign kms:GenerateMac kms:Verify kms:VerifyMac kms:ScheduleKeyDeletion kms:PutKeyPolicy \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table
```

Expected for an HMAC key: the verifier is allowed `kms:VerifyMac` only; the signer is allowed `kms:GenerateMac` only.
Expected for an asymmetric key: the verifier is allowed `kms:Verify` and `kms:GetPublicKey`; the signer `kms:Sign`.
Actions that do not match the key type are denied by the simulator only if no other policy allows them; a result of
`allowed` for a signing action on a verifier is a defect to report.
