## Why

The owner accepts the serverless price premium at up to a million users but requires that the limitation is always documented and shown at synth. Today nothing says where serverless stops being the cheapest, and a number copied into a document goes stale unnoticed, which for an auditor is a wrong answer.

Provenance: C12 (Q11). Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `models/limits`: constants for the request price components, the identity price per user and the account limits, each with its unit, source URL and the date it was read.
- `report_serverless_limits(scope, assumptions)` adds a CDK information annotation with the cost per million requests, the identity cost at the assumed user count, the crossover volume and the account limits.
- A warning annotation when a constant was read more than 180 days ago (N5).
- `docs/serverless-limits.md`: the method, the figures of `02-nonfunctional.md` and how to refresh them.

## Capabilities

### New Capabilities
- `serverless-limits-report`: the serverless price and scale limits of a blueprint, recorded with their source and date and printed when the stack is synthesised

### Modified Capabilities
None.

## Out of scope

- Reading live prices at synth: a network call in synth is rejected below.
- Budgets and billing alarms: the consumer's.
- Container alternative sizing beyond the crossover note.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Synth console output gains lines; the template does not change, and a test asserts it. A `cdk synth --strict` run treats the stale warning as a failure, which is intended: a stale price is a wrong answer, and the consumer acknowledges the warning knowingly.

## Depends on

Nothing. `add-serverless-composition` calls it.

Ready: yes
