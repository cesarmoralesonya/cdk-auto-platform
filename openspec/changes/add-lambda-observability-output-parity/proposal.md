## Why

`iden-q-tx-platform` step 5 (`adopt-lambda-observability`) measured library 2.5.0 against the prod `ObservabilityStack`
template (52 imported functions) and the output does not match yet. Path A of the earlier owner decision (Q3, G1 of
`docs/discovery/reference-architecture-closure`) is that the library reproduces the product's output, so the product
adopts the construct with a zero diff instead of an allowlist.

What already matches (measured, 104 alarms = 52 functions x 2 kinds): logical ids, `AlarmName` (`{fn}-errors`,
`{fn}-throttled`), threshold, period, statistic, dimensions, treat missing data `NOT_BREACHING` and the SNS action,
provided the `LambdaObservability` construct id is `Default` and the functions are imported from literal ARNs.

What still differs, each needing a library option:

1. `AlarmDescription`: the product has its own text; the library hardcodes `{kind} for the Lambda function {key}`.
2. The dashboard: the library always creates one with construct id `Dashboard`. The logical id changes from
   `dashboardC616E8C4` to `Dashboard9E4231ED`, and with the same `DashboardName` that is a named resource replacement
   CloudFormation refuses. The widgets also differ (product: an API widget plus, per function, Invocations, Errors,
   Throttles and p99 Duration; library: Errors, Throttles and Max Duration with a timeout annotation).
3. Dev has zero alarms by design (a cost decision), but `alarm_kinds=[]` raises ("an empty alarm_kinds would silence
   every alarm"), so dev cannot be expressed.

## What Changes

- `LambdaObservability(alarm_description=...)`: a callable `(function name, kind) -> str`. Default: the 2.5.0 text.
- `LambdaObservability(dashboard=False)`: no dashboard is created and `dashboard_name` is refused with it. Default
  `True`: the 2.5.0 dashboard, id and widgets. The product keeps its own dashboard in its own code (decision 3 of the
  design compares three options).
- `LambdaObservability(no_alarms_reason="...")`: the one explicit way to create no alarms. A non blank literal reason
  is required, is printed as a warning in the synth output and is kept in the construct metadata. `alarm_kinds=[]`
  keeps raising, with a message that names this option.
- Two adoption caveats are pinned by tests and written in `docs/lambda-observability.md`: the construct id `Default`
  and the key of an imported function.
- Version bump: minor, 2.5.0 to 2.6.0, by the release workflow after the owner approves the build.

## Capabilities

### New Capabilities
- `observability-output-parity`: description text, optional dashboard and a reasoned no-alarms mode of
  `LambdaObservability`

### Modified Capabilities
None. The unarchived change `add-lambda-observability-options` owns `observability-options`; this one adds a separate
capability so the two archive in any order.

## Out of scope

- The tx-platform adoption itself. Step 5 of tx-platform stays unticked until a release containing this change is
  pinned there.
- A widgets builder or any dashboard content in the library: the product's API widget and p99 Duration are product
  specific (E5 of Gate B).
- Fixing the key of an imported function. It is documented, not changed (design decision 5).
- The three non function alarms `api-5xx`, `passphrase-spray` and `api-latency`: they stay product code.
- New alarm kinds, tag handling, OK actions, composite alarms.
- Building any code in this pull request. This pull request holds the change artifacts only; the owner approves the
  design first.

## Consumer risk

Existing consumers: none. Every new option defaults to the exact 2.5.0 behaviour, and a test compares the default
template with `tests/snapshots/lambda_observability_2_4_0.json` (the 2.5.0 default equals it) and with the same call
that passes each new option at its default value. `alarm_kinds=[]` keeps raising, so no existing call becomes silent.
The new mode is reachable only by passing `no_alarms_reason`.

Containment for the adopter: the tx-platform pull request that pins the release carries the `Infra Diff` (E9), and the
fixture in this change reproduces the measured product shape so the diff is predicted before it is run.

## Depends on

2.5.0, which already holds `alarm_kinds`, `alarm_ids` and `alarm_name` from `add-lambda-observability-options`. That
change is still unarchived (its 4.1 and 4.2 are open); archiving order does not matter.

Ready: no. Draft: waits for the owner to answer the questions at the end of the design.
