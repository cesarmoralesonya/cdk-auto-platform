## Why

`iden-q-tx-platform` step 5 (`adopt-lambda-observability`) measured library 2.6.0 `LambdaObservability` against the
product's hand built observability stack with `scripts/infra_diff.py` and an empty allowlist. The product uses the
construct id `Default`, which CDK hides from logical ids, together with the 2.6.0 options (`alarm_kinds`, `alarm_ids`,
`alarm_name`, `alarm_description`, literal ARN functions, `dashboard=False`). Logical ids and properties match. Prod still
shows 104 differences, every one a `Metadata.aws:cdk:path` of a function alarm:

| | Path |
| --- | --- |
| Product (alarm built directly in the stack) | `iden-q-tx-platform-observability-prod/jwt-authorizer-errors/Resource` |
| Library 2.6.0 | `iden-q-tx-platform-observability-prod/Default/jwt-authorizer-errors/Resource` |

The logical id (for example `jwtauthorizererrors0701E2D2`) is equal on both sides, because CDK drops the segment `Default`
from the logical id but not from the path. Any construct id other than `Default` changes the logical ids instead, so
the id cannot fix the path. The consumer wants a diff of exactly zero with no allowlist entry and no normaliser
in its gate. `SplitKey` got `SplitKeyConstructPath` in 2.5.0 and `DomainEvents` got `DomainEventsConstructPath` in 2.6.0
for the same cause; `LambdaObservability` has no such option.

## What Changes

- `LambdaObservability(construct_path=...)`: `"nested"` (default, the 2.6.0 layout, byte for byte) or `"hand_built"` (or
  the `LambdaObservabilityConstructPath` enum). `"hand_built"` rewrites `Metadata.aws:cdk:path` of every resource the
  construct owns so the `<id>` level is dropped: each alarm, and the dashboard when it exists. It rewrites only a path CDK
  already wrote and never adds `Metadata` where there is none.
- The rewrite is an `Aspect` on the construct, so an alarm or any resource added under the construct after construction is
  covered.
- An unknown value, `None` or a non string raises `ValueError` at construction naming the argument and both values.
- Collision refusals at synth with `"hand_built"`: a construct or resource outside the instance that reports or owns one of
  the paths, and a second `hand_built` instance in the same scope that reports the same path. Each message names both
  sides, the path and the ways out.
- `LambdaObservabilityConstructPath` is exported from `cdk_auto_platform.packages.lambda_observability`.
- Docs in `docs/lambda-observability.md`: the option, the adoption recipe (`Default` plus `hand_built`), the caveat that
  `hand_built` does not replace the logical id rule of `Default`.
- Version: no bump in this change; it ships in one later minor together with the other pending changes (decision 9).

## Capabilities

### New Capabilities
- `lambda-observability-construct-path`: the path layout of `LambdaObservability` and the refusals around it

### Modified Capabilities
None. `lambda-observability` is the archived baseline and `add-lambda-observability-options` and
`add-lambda-observability-output-parity` own their option capabilities; a separate capability lets the changes archive in
any order, as `domain-events-construct-path` did.

## Out of scope

- The `CDKMetadata` `Analytics` string difference. It is inherent to using a new class and is an owner decision in the
  product, not a library option.
- Any change to an alarm id, name, description, threshold, period, statistic, treat missing data or action, and to the
  numeric option behaviour (`errors_threshold`, `throttles_threshold`, `duration_ratio`, `period`,
  `evaluation_periods`, `timeouts`).
- Any change to a logical id or resource property. The option rewrites `Metadata.aws:cdk:path` and nothing else.
- Placing the alarms directly in the caller's scope or making `LambdaObservability` something other than a `Construct`
  (logical ids would change, and a second construct with the same id throws).
- A normaliser or an allowlist entry in the consumer's diff gate.
- The product's own dashboard. The product passes `dashboard=False`; the option still covers the default dashboard
  (decision 3), but nothing here changes how the product builds its own.
- Adopting the option in tx-platform: that is its own change after the release and its pin.
- Building any code in this pull request. It holds the change artifacts only; the owner approves the design first.

## Consumer risk

Existing consumers: none. `construct_path` defaults to `"nested"`; a golden file test pins the default template, path
metadata included, to the 2.6.0 output. `"hand_built"` changes `Metadata.aws:cdk:path` only, which CloudFormation
ignores, so it is no replacement and no update of a resource. The one new failure mode is a refusal at synth when a
reported path is ambiguous, and it only exists for a consumer that opted in. The aspect and the validation attach only
with `"hand_built"`, so the default construct carries no new node. The release is a minor and shares its version with the
other pending changes; nothing in this change may land in a patch.

## Depends on

2.6.0. `add-lambda-observability-options` and `add-lambda-observability-output-parity` are already in 2.6.0. The
`DomainEvents` path helper is reused (decision 4); that refactor must keep the 2.6.0 `DomainEvents` templates equal.

Ready: no. Gate B decisions are open (see the Gate B block of the design); the owner approves before any code is built.
