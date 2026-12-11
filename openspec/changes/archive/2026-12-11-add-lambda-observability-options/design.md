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

- 2026-12-11: built on branch `feature/add-lambda-observability-options` against 2.4.0, tests first. Version not bumped and no release (4.1 and 4.2 stay open: the owner serialises releases).
- What was read for 1.2: `iden-q/iden-q-tx-platform` was reachable (read only clone at 71ec590), and `server/aws/cdk/stacks/observability_stack/infrastructure.py` was read in full. Nothing in 1.2 is unverified at source level. Not verified: any deployed state (no AWS access), so the logical ids in the prod stack were derived from the code, not read from CloudFormation.
- iden-q alarm kinds, ids and names (prod only): per Lambda `{short}-errors` (name `{function_name}-errors`, metric Errors) and `{short}-throttled` (name `{function_name}-throttled`, metric Throttles), where `short` is the function name without `{company}-{product}-{env}-`; threshold 1, 5 minutes, one evaluation period, `NOT_BREACHING`, SNS action on the stack topic. No duration alarm. Three more alarms are not Lambda alarms and stay product code: `api-5xx`, `passphrase-spray`, `api-latency`.
- Options built: `alarm_kinds` (default all three), `alarm_ids` (kind to suffix string or callable), `alarm_name` (callable of function name and kind). Defaults equal 2.4.0: `tests/snapshots/lambda_observability_2_4_0.json` is the full template from the unchanged source, and the test passes against both. One addition beyond the three requirements, needed by the same adoption: when `Duration` is not requested, a function without a known timeout no longer raises and its dashboard widget omits the timeout line.
- Probe against a hand built copy of the iden-q alarms (two functions, library with kinds Errors and Throttles, ids and names as above): alarm names, threshold, period, comparison, missing data and actions are equal. Differences that remain, none of which the three options can remove, so path A is NOT zero diff yet:
  1. Logical id: the library creates alarms under its own construct, so the logical id gets the `Obs` path and a new hash (`authcommandserrors76A282AC` against `ObsauthcommandserrorsB1FA31BB`). Alarms with a fixed name cannot be replaced in place, so a deploy would fail on the name. Caller workaround, tested: `override_logical_id` on `obs.alarms[...]`, with the deployed ids.
  2. `AlarmDescription`: the library writes `{kind} for the Lambda function {name}`; iden-q has its own text.
  3. Dimension `FunctionName`: for an imported function the library emits an ARN derived expression, iden-q a literal string.
  4. Imported functions are keyed by construct id, so iden-q must import each function with its full name as construct id.
  5. The dashboard differs in every respect (widgets, metrics, name); the proposal leaves dashboards out of scope.
  Owner decision needed: a follow up change adding a description option and a literal-name metric option (or an option to place alarms in the parent scope so logical ids match), or accept an allowlisted diff in iden-q's `Infra Diff`. Not built here: the approved spec has three requirements.
- Verification: `pytest` 927 passed (aws-cdk-lib 2.278.0); `openspec validate add-lambda-observability-options --strict --no-interactive` valid. Corner case and security reports for 2.1 and 2.2 are under `corner-cases/` and `security/`, both PASS, not produced by the official agents.

- 2026-12-11, closing: Released in 2.5.0 (tag 2.5.0, PyPI lists 2.5.0, read 2026-12-11). Tasks 4.1 and 4.2 ticked and the change archived; the earlier notes that the release was left to the owner are history, the release has happened.
