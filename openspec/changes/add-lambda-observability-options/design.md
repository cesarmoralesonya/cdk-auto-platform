## Context

The comparison and the owner decision are in `iden-q-tx-platform/openspec/changes/adopt-lambda-observability`.

## Decisions

### 1. Options with defaults equal to today
Rejected: changing the default alarm set, a breaking change for every consumer whose alarms page someone.

### 2. The alarm kind list is explicit and validated
An unknown kind raises naming the valid ones. Rejected: free text flags that fail silently on a typo.

### 3. A name function, not a template string
The function receives the function name and the alarm kind and must return a non blank string within the CloudWatch
limit. Rejected: a format string, which cannot express a product's existing names.

## Threat model

Assets: the alarms that page on a failure. Abuse: an option that turns off every alarm (refused: at least one kind is
required), a name collision (refused with both names).

## Operations

Rollback: do not pass the options. Post check: synth equals 2.4.0 by default.

## Migration plan

Land, release as a minor version, then iden-q-tx-platform raises its pin in its own pull request.

## Risks and trade-offs

Each option widens the surface the library must keep stable. Only the three the adoption needs are added.

## Open questions

None.

## Log
