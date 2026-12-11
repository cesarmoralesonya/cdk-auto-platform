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
