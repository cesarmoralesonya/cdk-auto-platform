## Context

From the discovery in the marketplace repository (`docs/discovery/iac-capability`), validated at Gate A on 2026-12-09.

## Decisions

### 1. Required `repositories`, no default

Rejected: A default of the current repository inferred at synth. The library cannot know the repository; guessing would reintroduce a silent default.

### 2. Reject `*` and `owner/*`

Rejected: Allow an organisation wide wildcard behind a flag. An org wide trust is the same class of mistake at smaller scale; a consumer that really wants it can list repositories.

### 3. `StringLike` on `sub` with the repository prefix

Rejected: `StringEquals` on an exact sub. An exact sub forces one claim format per trigger (branch, tag, environment, pull request); the prefix keeps one role per repository and `environments` narrows when asked.

### 4. Major version 2.0.0

Rejected: A minor with a deprecation period. Silently keeping the broad trust during the period keeps the vulnerability alive; consumers pin exactly, so the break is opt in at upgrade.

## Threat model

Spoofing: another repository's workflow assumes the role (the current defect). Elevation: a fork's pull request workflow assumes it, since fork subs carry the fork's owner. Tampering: a wildcard slipped into `repositories`. Information disclosure: none. Denial: a malformed trust document blocks the deploy role; covered by a synth test.

## Operations

No new runtime resource. Rollout: consumer upgrades, passes `repositories`, deploys the stack; CloudFormation updates the trust document of the existing role. Rollback: pin the previous version (which restores the broad trust, so rollback is a decision, not a default). Observability: CloudTrail `AssumeRoleWithWebIdentity` events show the `sub`.

## Log

- 3.2: the CloudFormation reference for `AWS::IAM::Role` states "Update requires: No interruption" for `AssumeRolePolicyDocument` and "Replacement" for `RoleName`. The role name is unchanged, so the update edits the trust document in place.
- 3.3: IAM `simulate-principal-policy` does not evaluate trust policies, so there is no IAM simulation command for this. `docs/github-oidc-trust.md` gives the owner `get-role` to inspect the condition and an assume test from a listed and an unlisted repository. Not run here.
- 2.1: `environments=[]` raises rather than meaning "any environment", so an empty list cannot widen the trust. `OneTimePipelinesIamStack` passes `repositories` and `environments` from the GitHub entry of `OidcParams.config`.
- Version 1 passed `aud` only; `sub` is added as a `StringLike` list, which IAM evaluates as OR across values.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 17, commit `02b021a`.
- Release: shipped in `Version updated from 1.2.0 to 2.0.0` (commit `ed94b6a`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- Corner case and security reports exist under `corner-cases/` and `security/` (retroactive, PR 26, commit 915a4ec); they state that they are not the official gate.
- Not run here, carried from the Log: the assume test from a listed and an unlisted repository (`docs/github-oidc-trust.md`). Checked by the owner against a real role.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
