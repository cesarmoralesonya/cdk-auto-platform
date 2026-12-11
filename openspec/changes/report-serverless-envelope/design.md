## Context

Numbers and the iden-q profile are in `docs/discovery/reference-architecture-closure/02-nonfunctional.md`. The library
layers apply: declarations and pure functions in `models/limits`, the annotation in `packages/serverless_limits`.

## Decisions

### 1. A new workload declaration beside the old assumptions
Rejected: extending `ServerlessAssumptions`. It is published API, and its Cognito default would keep meaning "the
workload" when it is only a reference.

### 2. The identity line follows the mechanism
`cognito` prints the tier cost; `custom-authorizer` prints the authorizer line only; `custom-authorizer + usage-plan` adds the key limits. Rejected: always Cognito (wrong for iden-q).

### 3. Refuse above a limit, warn at 80 percent
Concurrency is peak per second times the seconds of the command plus the authorizer when its cache TTL is 0. Rejected:
printing only, because a printed overrun is read once and forgotten; the owner chose refusal.

### 4. Raising a limit is a declaration with a reason
`raised_limits` names the limit, the new value and why; a blank reason is refused. Rejected: a boolean to silence the
check, which is a fallback to permissive.

### 5. Fixed monthly lines are a parameter
Rejected: Kinesis or Config in the library. At low volume they, not requests, are the bill, and they are the product's.

### 6. The report stays a pure function of its arguments and `today`
No network, no reads of the account. Rejected: querying Service Quotas, which would make a build depend on an account.

## Threat model

Assets: the accuracy told to the owner and the auditor. No runtime entry point, no secret, no personal data. Abuse
cases: a stale number presented as current (warning), an assumption presented as a measurement (printed with it), a limit
silenced without a reason (refused), a limit unit mix up (each constant carries its unit; tests assert the pairs).

## Operations

Observable in `cdk synth` output and the construct tree. Rollback: stop calling the helper or remove `workload`.
Post check: synth of the fixture prints one information line and no warning when under 80 percent.

## Migration plan

1. Land model, evaluation, report and docs in one pull request, with the template equality test.
2. Minor release by the workflow.
3. `adopt-serverless-envelope` in iden-q-tx-platform calls it from `app.py`.

## Risks and trade-offs

The linear scaling of users from the binding limit assumes the same profile at higher volume; the annotation says so.
A consumer with heavy endpoints must declare them or the average hides them.

## Open questions

None that change what is built.

## Log
