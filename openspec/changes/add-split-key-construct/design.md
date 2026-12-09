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

Empty until the work starts; each task writes what it taught that this design did not say.
