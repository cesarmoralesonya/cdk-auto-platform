## Context

Measured comparison on 2026-12-10 in the adoption change: names, ids, retention, redrive and filters are reproduced;
the differences are the ones listed in What Changes.

## Decisions

### 1. Options, not a second construct
Rejected: a legacy sibling construct, a second thing to maintain with the same resources.

### 2. TLS and encryption stay on by default and become switchable
Rejected: turning them off by default, a security regression for every consumer. The product opts out of nothing: it keeps
its current queues until its own pull request turns hardening on.


### 3. The subscription dependency is unconditional
Rejected: an option for it, because no deployment benefits from the missing edge.

## Threat model

Assets: message integrity and confidentiality in transit and at rest. Abuse: an option that silently weakens a consumer
(defaults are the secure ones; turning one off appears in the template diff of the consumer), a topic with no consumer
that publishers can still reach (the publisher grant is unchanged).

## Operations

Rollback: do not pass the options. Post check: synth of a default fixture equals 2.4.0 plus the subscription dependency only.

## Migration plan

Land, release a minor version, tx-platform pins it and passes the options in `adopt-domain-events-package`.

## Risks and trade-offs

Two flags that weaken security exist after this change. Mitigation: they are named for what they turn off and documented as a migration aid.

## Open questions

None that change what is built.

## Log

- 2026-12-11 Built on branch `feature/add-domain-events-adoption-options` after Gate B. Tasks 1.1 to 3.4 done in the same pull request; the version was not bumped.
- 2026-12-11 Task 1.2: the property table of the adoption change lives in another repository and was not readable here; the differences were checked against the measured list in the brief. Consumerless topic, `DisplayName`, the 5 second window, the subscription `DependsOn`, TLS only policies (topic, queue and dead letter queue policies) and SQS managed encryption each map to an option or to the dependency; the narrower poller grant maps to E7 and has no option.
- 2026-12-11 Reading 1: "zero consumers" is the opt in `allow_no_consumers`, because 2.4.0 raises on an empty list and defaults must equal 2.4.0.
- 2026-12-11 Reading 2: the requirement text "still grant its publishers" is not buildable, the package never grants publish; the grant is unchanged and the adopter grants it. The requirement wording needs the owner's correction (see `corner-cases.md`).
- 2026-12-11 `sqs_managed_encryption=False` deletes `SqsManagedSseEnabled` from the template because CDK would write `false`. `ids.dead_letter_queue_policy` with `tls_only_policies=False` raises, since that policy does not exist.
- 2026-12-11 Task 3.4: commands written in `iam-simulation.md`, not run against any account.
- 2026-12-11 Task 4.1 left unticked on purpose: releases are serialised by the owner across three parallel sessions, so no version bump and no release here. 4.2 stays open until the owner releases, merges and archives.

- 2026-12-11, closing: Released in 2.5.0 (tag 2.5.0, PyPI lists 2.5.0, read 2026-12-11). Tasks 4.1 and 4.2 ticked and the change archived; the earlier notes that the release was left to the owner are history, the release has happened.
