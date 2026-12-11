## Why

`iden-q-tx-platform` cannot adopt `LambdaObservability` with a zero diff: the library adds a duration alarm and names
alarms and ids its own way. The owner chose path A: the library reproduces the product's output (Q3).

Provenance: G1 of `docs/discovery/reference-architecture-closure`; `adopt-lambda-observability` of iden-q-tx-platform.

## What Changes

- `LambdaObservability` options: which alarm kinds to create, the construct id of each alarm, and an alarm name function.
- Defaults keep the 2.4.0 output exactly.
- `docs/lambda-observability.md` lists the options and the one rule: an option never silences an alarm kind without naming it.

## Capabilities

### New Capabilities
- `observability-options`: choice of alarm kinds, ids and names of `LambdaObservability`

### Modified Capabilities
None.

## Out of scope

- New alarm kinds.
- The tx-platform adoption (its own change).
- Dashboards beyond the existing one.
- Anything product specific.

## Consumer risk

None for existing callers: a test asserts the default template equals 2.4.0 byte for byte.

## Depends on

Nothing.

Ready: yes
