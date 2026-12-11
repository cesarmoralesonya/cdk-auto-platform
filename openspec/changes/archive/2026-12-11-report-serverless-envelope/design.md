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

2026-12-11, build (one session, branch `feature/report-serverless-envelope`).

- 1.1: the new tests were run against the base commit with only the tests present: all four files fail at collection with `ModuleNotFoundError` for `serverless_workload` and `serverless_envelope` (the right reason: the modules do not exist). 1.2: `tests/limits/envelope_fixtures.py` pins the profile of `02-nonfunctional.md`; the evaluation gives concurrency 170 of 800, binding at about 4,706 requests per second (about 4.7 million users at the same profile), request path 9.73 USD per million and 973 USD per month, warning at 3,765 requests per second.
- 2.1 to 2.4: `models/limits/serverless_workload.py`, `models/limits/serverless_envelope.py`, `packages/serverless_limits/envelope_report.py`, and `workload=` on `ServerlessPlatformBuilder.build`. `ServerlessAssumptions` and `report_serverless_limits` keep their signatures; the only change to `serverless_limits.py` is one added public function, `function_cost_per_million`. 1,052 tests pass.
- 2.5: `docs/serverless-limits.md` gains the envelope section; a test ties each limit row to its constant and unit and pins the worked figures.
- 3.1: `openspec validate report-serverless-envelope --strict --no-interactive` is valid. 3.2: the template equality tests (direct on a stack, and through the builder for both styles) pass; they compare the synthesised JSON of every stack. 3.3: reports under `corner-cases/3.3.md` and `security/3.3.md`, both PASS, written by the build session and not by the ltzvf agents.

Interpretations to confirm (nothing in the approved text decided them):
- The authorizer profile is required for the custom authorizer mechanisms and may be left out for Cognito, so a Cognito workload with no Lambda authorizer is not charged one. The spec says the profiles are required.
- When a `workload` is passed to the builder it replaces `report_serverless_limits` (whose Cognito line is wrong for a custom authorizer); passing both is refused.
- Two refusals the spec does not list: a burst below the peak, and a peak below the average rate the users and requests imply (a per month figure given per second). A limit the source says cannot be raised (burst, API keys, plans, cache maximum, partition) cannot be declared raised; a raised value must exceed the recorded one; a concurrency budget above the account limit is refused.
- The first stale warning is 2027-06-09, not 2027-06-08: the rule warns above 180 days and day 180 does not warn. The rule and its tests are untouched; the docs and the message say 2027-06-09. The refresh task stays dated 2027-05-25.

Not verified:
- semgrep and pip-audit were not run (see `security/3.3.md`). The corner case and security passes were not done by the dedicated agents.
- Whether CDK deduplicates the same annotation if the helper is called twice on one scope (corner case C7).
- Real Lambda and API Gateway behaviour: every figure is computed from the recorded constants, not measured.

Task 4.1 is not done and stays unticked: no version bump and no release in this pull request, because releases are serialised by the owner across three parallel sessions. 4.2 waits for the release, the merge and the archive. Migration step 3 (`adopt-serverless-envelope` in iden-q-tx-platform) is a separate change.


- 2026-12-11, closing: Released in 2.5.0 (tag 2.5.0, PyPI lists 2.5.0, read 2026-12-11). Tasks 4.1 and 4.2 ticked and the change archived; the earlier notes that the release was left to the owner are history, the release has happened.
