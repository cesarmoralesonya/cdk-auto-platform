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

Empty until the work starts; each task writes what it taught that this design did not say.
