## Why

The owner cannot promise zero to one million users unconditionally, and the synth must show where the declared workload
stops being safe. `report_serverless_limits` prints a reference workload with the Cognito cost for every consumer, never
says which limit binds first, cannot refuse, and is reached only through `ServerlessPlatformBuilder`, so
`iden-q-tx-platform`, which adopts components one at a time, prints nothing.

Provenance: G8, L1 to L4 of `docs/discovery/reference-architecture-closure/01-functional.md`; owner answers Q4, Q5, Q7 (2026-12-11).

## What Changes

- `ServerlessWorkload` declaration: users, requests per user, peak and burst per second, command and authorizer profiles
  with cache TTL, API keys and plans, mechanism, concurrency budget, optional hottest key writes per second, fixed monthly
  lines and `raised_limits` (limit, value, reason).
- `evaluate_envelope(workload)`: per limit the declared value, the limit, the percentage used and a verdict; the binding
  limit and the users it implies; the cost lines by mechanism.
- `report_serverless_envelope(scope, workload, today)`: one information annotation, one warning per limit at 80% or more,
  an error that raises at synth above a limit not named in `raised_limits`, and the existing stale warning.
- `ServerlessPlatformBuilder.build` accepts a `workload` and calls the envelope; `report_serverless_limits` is unchanged.
- `docs/serverless-limits.md`: method, the refresh task (due 2027-05-25, first stale warning 2027-06-08) and the owner.

## Capabilities

### New Capabilities
- `serverless-envelope`: the declared workload of a serverless stack, evaluated against the recorded limits and printed or refused at synth

### Modified Capabilities
None.

## Out of scope

- Reading live prices or quotas at synth.
- Budgets and billing alarms (the consumer's).
- Per endpoint profiles beyond one command and one authorizer profile (a heavy endpoint declares a second workload).
- Anything product specific: fixed lines, names and numbers are parameters.
- Changing `ServerlessAssumptions` or `report_serverless_limits`.
- Any change in xtellaris.

## Consumer risk

The template does not change (a test compares it with and without the report). A consumer that adopts the envelope can
now see a synth refusal; that is the point and it names the limit and the way out. Existing callers are untouched. A
`cdk synth --strict` run fails on the stale warning from 2027-06-08, which is intended.

## Depends on

Nothing.

Ready: yes
