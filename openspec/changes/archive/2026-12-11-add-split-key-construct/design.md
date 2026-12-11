## Context

From the discovery in the marketplace repository (`docs/discovery/iac-capability`), validated at Gate A on 2026-12-09.

## Decisions

### 1. Two grant methods, not one

Rejected: A single `grant` with an action list. A caller could ask for both by mistake; two methods make the split the only way.

### 2. Explicit spec allow list

Rejected: Any `KeySpec`. A symmetric encryption key cannot sign; accepting it would create a useless key silently.

### 3. Retain on delete by default

Rejected: Destroy with the stack. Deleting a signing key invalidates every token it signed; a consumer must opt in to removal.

## Threat model

Elevation: a verifier role gaining a signing action (the central threat; negative test on the grant). Tampering: a key policy that lets any principal in the account use the key; the policy is asserted. Repudiation: key use is logged by CloudTrail, documented. Denial: scheduled deletion; the pending window and retention are asserted.

## Operations

Failure mode: a spec CDK does not yet support raises at synth with the reason, or is created through the low level resource if the design decides so (verify in task 1.1). Rollback: removal is retained by default.

## Log

Each task writes what it taught that this design did not say.

- 1.1: the pinned CDK (aws-cdk-lib 2.278.0) synthesises every spec on the allow list through the L2 `kms.Key`: HMAC 224 to 512, RSA 2048 to 4096, the ECC signing curves and ML_DSA 44, 65 and 87. No low level resource is needed. `SM2` and `SYMMETRIC_DEFAULT` are excluded: the first is region limited and also encrypts, the second cannot sign.
- 2.2: grants use `iam.Grant.add_to_principal`, which edits the identity policy only. The CDK `key.grant` would add key policy statements when the default key policy feature flag is off, which would break the "key policy carries no principal grant" requirement. The consequence is that a cross account grantee is not supported; documented.
- 2.2: the verifier of an asymmetric key also gets `kms:GetPublicKey`, so it can verify offline. It is a read of public material and not a signing action.
- 2.1: automatic rotation is explicitly off. KMS rotates symmetric encryption keys only.
- 3.2: the live rates were read on 2026-12-10 from the public pricing file (EU Ireland). Key $1 per month, standard and RSA_2048 requests $0.03 per 10,000, other asymmetric requests $0.15 per 10,000. The file has no line for HMAC or ML_DSA requests, so those two rates are recorded as not verified in `docs/split-key.md`.
- 3.3: the simulation commands are in `docs/split-key.md`; the owner runs them, they were not run here.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 18, commit `b3856ca`.
- Release: shipped in `Version updated from 1.2.0 to 2.0.0` (commit `ed94b6a`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- Corner case and security reports exist under `corner-cases/` and `security/` (retroactive, PR 26, commit 915a4ec); they state that they are not the official gate.
- Not verified, carried from the Log and `docs/split-key.md`: the HMAC and ML_DSA request rates, and the simulation commands of 3.3, which the owner runs.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
