## Context

Evidence: the measurement of library 2.6.0 `LambdaObservability` against the product's observability stack in tx-platform
step 5, relayed by the parent session on 2026-12-11 (not re-measured here), the 2.6.0 source
(`src/cdk_auto_platform/packages/lambda_observability/observability.py`), and the two sibling changes whose pattern this
one mirrors: `split-key-construct-path` (2.5.0, `SplitKey`, a pass in `__init__`) and `add-domain-events-construct-path`
(2.6.0, `DomainEvents`, an aspect plus a validation). Nothing was synthesised for this draft: the build environment of this
session has no `aws-cdk-lib` installed, so every statement about CDK behaviour below rests on the published sibling code
and on the sibling tests that already pass on 2.235.1 and 2.278.0. Task 1.2 turns each of them into a failing test first.

Figures, each with unit, source and read date:

| Figure | Value | Source | Read |
| --- | --- | --- | --- |
| Path metadata differences, prod | 104 differences, each one `Metadata.aws:cdk:path` of one function alarm | tx-platform step 5, `scripts/infra_diff.py`, empty allowlist, library 2.6.0, via parent session | 2026-12-11 |
| Other differences in that measurement | none reported besides the `CDKMetadata` `Analytics` string (out of scope) | same | 2026-12-11 |
| Logical ids | equal, for example `jwtauthorizererrors0701E2D2` | same | 2026-12-11 |
| Product path against library path | `S/jwt-authorizer-errors/Resource` against `S/Default/jwt-authorizer-errors/Resource` | same | 2026-12-11 |
| Product dashboard | the product keeps its own dashboard and passes `dashboard=False`, so the 104 contain no dashboard row | same | 2026-12-11 |
| CDK versions to compare | aws-cdk-lib 2.235.1 and 2.278.0 | `split-key-construct-path` task 3.2, `add-domain-events-construct-path` task 4.2 | 2026-12-11 |

Not verified in this session: the dashboard path of the product (the product has none created through this construct, so
decision 3 is argued from the library alone and the product fixture has no dashboard row); that the 104 split as
functions times kinds (the parent session gave the total only, and the product mixes kinds per function through
`alarm_kinds`, so no count is derived here).

## Consistency with earlier decisions

- E6 of Gate B (`docs/discovery/reference-architecture-closure/03-decisions.md`): an option whose default keeps today's
  output and which reproduces the product's output when set. The same shape as `SplitKeyConstructPath` and
  `DomainEventsConstructPath`.
- E5: no product names in the library. The rule is structural; the product's `Default` and `jwt-authorizer` appear in the
  fixture of tests only as literals of a measured layout, as the `DomainEvents` fixture did.
- The 2.6.0 option decisions are untouched: construct id `Default`, `alarm_ids`, `alarm_name`, `alarm_description`,
  `dashboard`, `no_alarms_reason` keep their meaning, and `construct_path` is orthogonal to each.

## Decisions

### 1. `construct_path`: the `SplitKey` and `DomainEvents` design, mirrored
A `LambdaObservabilityConstructPath` enum, `NESTED` (default) and `HAND_BUILT`, also accepted as the strings `"nested"`
and `"hand_built"`. An unknown value, `None` or a non string raises `ValueError` at construction, before anything is
created, naming the argument and both values. Same enum shape, same names, same message pattern as the two siblings, so a
consumer of the three constructs learns one option.
Rejected: a boolean such as `flat_path=True` (cannot name the layout, cannot grow, an unknown value is silently truthy or
falsy); a free text path (lets a caller write any string into the metadata and defeats the diff the option exists to make
honest); a `construct_id` of `None` or `""` to mean "no level" (CDK refuses an empty id, and the id of `Default` already
carries a meaning for logical ids); placing the alarms in the caller's scope (a second construct with the id throws, and
every logical id of a deployed consumer would change); a normaliser in the consumer's gate (an empty allowlist is a
deliberate control, and a rule that drops `aws:cdk:path` hides every future path difference).

### 2. What `hand_built` rewrites, and how
It drops the `<id>` segment of the `LambdaObservability` from `Metadata.aws:cdk:path` of every `CfnResource` under it:
each `AWS::CloudWatch::Alarm` and the `AWS::CloudWatch::Dashboard` when it exists. It changes nothing else, so logical ids,
properties, `AlarmActions`, tags and `DependsOn` are the 2.6.0 ones and every 2.6.0 option keeps its meaning. It rewrites
only a path CDK already wrote, so with path metadata off the template has no `Metadata`, with or without the option.
The rewrite is an `Aspect` on the construct, not a pass in `__init__`. `SplitKey` owns a closed tree (a key and an alias)
and could rewrite once; the tree of `LambdaObservability` is open: it is a public `Construct`, so a consumer can create an
alarm or any resource under it after construction (`cloudwatch.Alarm(obs, "Extra", ...)`). An aspect reaches every
`CfnResource` at synth whatever order it was built in. Rejected: a pass in `__init__`, which misses a resource created
after construction and leaves a silent path difference in the same template that claims to be hand built.

### 3. The dashboard path
The default dashboard is `cloudwatch.Dashboard(self, "Dashboard", ...)`, so with `nested` it reports
`<scope>/<id>/Dashboard/Resource`, and with `hand_built` it reports `<scope>/Dashboard/Resource`, the path of a
`cloudwatch.Dashboard(stack, "Dashboard", ...)` built directly in the stack. This is the same rule as the alarms: drop the
`<id>` level, nothing else, so the option is correct for the default dashboard even though the measured product passes
`dashboard=False` and keeps its own. Consequences:
- The dashboard construct id stays `Dashboard`. A product whose own dashboard has another id than `Dashboard` and wants the
  library one cannot state it (there is no `dashboard_construct_id`); that is not asked for here and is a later option if a
  product needs it. Rejected now: a `dashboard_construct_id` argument, because the measurement has no dashboard row and an
  option without a measured use is speculation that a published version keeps forever.
- A sibling named `Dashboard` in the same scope, which a product dashboard built with the common id `Dashboard` would be,
  collides under `hand_built` and is refused (decision 5). The remedy the message names is `dashboard=False`, which is
  exactly what the measured product does.
- With `dashboard=False` there is no dashboard resource and nothing to rewrite; the alarms alone are covered.
Rejected: leaving the dashboard on the nested path ("alarms only"), which would make a consumer who adopts the default
dashboard see one path difference per construct and need an allowlist entry, the exact problem the option removes.

### 4. A shared path helper, not a third copy
`DomainEvents` already holds `_HandBuiltPaths` (the aspect), `_PathCollisionValidation` and `_owner_of`, all private to
`domain_events.py`, and `SplitKey` holds a variant for its closed tree. `LambdaObservability` needs the same aspect and the
same collision check, parameterised by the owner type for the message. Decision: move the aspect and the validation into
one internal module used by both constructs (the message names the construct class), and keep `SplitKey` as it is (its
closed pass is a different mechanism and was published in 2.5.0). The `DomainEvents` templates and messages must stay equal:
a test compares them to the 2.6.0 snapshots before and after the move, and the existing `DomainEvents` path tests pass
unchanged.
Rejected: copying the code (the no technical debt rule; a fix to one copy would not reach the other); making the
`LambdaObservability` import a private name from `domain_events.py` (couples two packages through a private name, and
`lambda_observability` would then import `aws_cdk` aspects it does not otherwise need from an unrelated package).
Owner decision G3 below: this refactor touches a published construct's source, though not its output.

### 5. What it refuses (fail closed)
1. Unknown, `None` or non string `construct_path` raises `ValueError` at construction naming `'nested'` and `'hand_built'`.
2. With `hand_built`, a validation fails synth when a construct or resource outside the instance already owns or reports a
   path the instance reports. The check compares the effective `Metadata` path of every resource under the instance with
   the construct path and the effective `Metadata` path of everything else in the same scope, so a sibling `Dashboard`, a
   hand built alarm with the same id, and a second `hand_built` `LambdaObservability` reporting the same path are one check.
   The message names the path, both owners and the ways out: rename the other construct, give each instance its own alarm
   ids (`alarm_ids`) and dashboard setting (`dashboard=False` on all but one), or pass `construct_path='nested'`.
3. The check is a construct validation (it runs at synth after the aspects), so a child added after construction is also
   caught. It is quiet when path metadata is off, because no path is reported then.
4. It does not refuse a combination with any other argument: the option cannot change a logical id, so no combination is
   unsafe (decision 6 lists them). Refusing `hand_built` without construct id `Default`, or with another id, would block
   a new consumer that only wants the tidy path.
Rejected: warning and continuing on a collision (nothing reads a warning at synth); refusing at construction by scanning
the scope (the sibling may be created after this instance, so only the synth time check is complete); refusing two
`hand_built` instances in one scope outright (distinct alarm ids and `dashboard=False` on one make it valid).

### 6. Interplay with the other options
| Combination | Behaviour | Why |
| --- | --- | --- |
| `no_alarms_reason` with `dashboard=True` | Dashboard rewritten, no alarm exists | The dashboard is still a resource the instance owns. |
| `no_alarms_reason` with `dashboard=False` | Accepted; the aspect and the validation find nothing | The instance owns no resource, so the option is a harmless no-op. Refusing would break a parametrised call; the no alarms warning and metadata are unchanged. |
| `alarm_kinds`, `alarm_ids`, `alarm_name`, `alarm_description` | Only the kind or id decides which alarm exists and its construct id; the rewrite drops the instance level whatever the id | The reported path is `<scope>/<alarm construct id>/Resource`, so `alarm_ids` is what makes it equal the product's `jwt-authorizer-errors`. |
| `alarm_topic`, `dashboard_name`, `timeouts`, thresholds, `period`, `evaluation_periods` | No effect on the path | None of them creates a construct. |
| `dashboard=False` | No dashboard path | See decision 3. |
| Construct id `Default` | Required for logical ids, unrelated to the path | `Default` hides the segment from the logical id, `hand_built` hides it from the path; the adoption recipe needs both. Neither implies the other. |
| `construct_path` and `NO_ALARMS_METADATA` | Unchanged | The reason lives on construct metadata of the instance, not on a `CfnResource`, so the aspect never touches it. |

### 7. Two instances in one scope, and alarms added later
Two `hand_built` instances in one scope are valid when every reported path is distinct; construct ids cannot repeat in one
scope, so the second instance has another id such as `Extra`, and its alarm ids and `dashboard` must differ from the
first's (the common failure: both monitor the same function with default ids, and both report `S/<fn>-Errors/Resource`,
refused naming both ids and the path). One `nested` and one `hand_built` instance cannot collide through the `<id>` level,
only through a path the `hand_built` one reports that the `nested` one owns, which the same check covers. A resource added
under an instance after construction (for example `cloudwatch.Alarm(obs, "Extra", ...)`) is rewritten at synth by the
aspect, and is part of the collision check. An alarm added next to the instance (in the caller's scope) is not owned by it
and is untouched, but it is a candidate for a collision.

### 8. The default stays 2.6.0 byte for byte
A published version is forever. A golden file test builds the default fixture with path metadata on and compares it with a
pinned `tests/snapshots/lambda_observability_2_6_0_paths.json`, generated from the unchanged 2.6.0 source before any
implementation (task 1.1), through the repository's own `assert_matches_snapshot` helper and its `UPDATE_SNAPSHOTS=1` rule.
It is a new snapshot, not `lambda_observability_2_4_0.json`, because the 2.4.0 file was taken without path metadata and
cannot prove the paths. The fixture exercises every default: three kinds, `alarm_topic`, the dashboard, and it is repeated
with `construct_path="nested"` and with each other 2.6.0 option at its default. The aspect and the validation are attached
only with `hand_built`, so the default tree has no new node and no new aspect.

### 9. Release and compatibility
No version bump in this pull request and no release: the change ships in one later minor together with the other pending
changes, and the owner serialises releases. The minor is correct because the option is additive and opt in; a consumer
that never passes `construct_path` sees no change. The aws-cdk-lib matrix (2.235.1 and 2.278.0) runs the whole suite and
the fixture, because aspects and path metadata handling differ between CDK minors and a template equal on one but not the
other would be a silent break for a consumer on the other.

## Edge cases

1. Path metadata disabled: no `Metadata` on any resource, with and without the option; the validation is quiet.
2. `Default` as the construct id with `hand_built`: path `S/<alarm id>/Resource`; logical ids equal the 2.6.0 ones.
3. Any other construct id with `hand_built`: the path loses the id, the logical ids keep it (they are unchanged by the
   option); adopting needs `Default` for the logical ids, unrelated to this option.
4. The instance sits in a scope that is not the stack (a `Construct` inside a stack, or a nested stack): the reported path
   is `<scope path>/<alarm id>/Resource`, the path of the alarm if built in that scope, as in `DomainEvents`.
5. Imported functions by literal ARN and by name: the function is not owned by the instance, so its path is never touched.
6. An alarm id equal to a function construct id of the caller (for example both `fn`): reported paths `S/fn/Resource` of the
   alarm and of the function collide only if the function reports `S/fn/Resource` (a `lambda.Function` does); refused with
   both owners named.
7. `alarm_ids` giving two alarms the same id is already refused at construction by 2.6.0 and is unchanged.
8. A dashboard and an alarm id `Dashboard` is already refused by 2.6.0 (`DASHBOARD_ID`) and is unchanged.
9. An alarm created under the instance after construction whose id matches another alarm path: refused at synth by the
   same check.
10. The aspect only rewrites a `CfnResource` whose metadata already holds the path; a resource that CDK did not decorate
    (path metadata off, or `cfn_options.metadata` empty) is skipped, never given `Metadata`.
11. A `Stack` with `aws:cdk:path` metadata set by something other than CDK on an owned resource: the aspect overwrites that
    one key only, as in the siblings.
12. A second `hand_built` instance in a different scope reporting an equal relative path: no collision, the full paths differ.
13. A `hand_built` instance created inside another instance is not a supported composition; if the two report one
    path the validation refuses it, otherwise each aspect rewrites only its own subtree prefix. Compose by siblings.
14. Synth of the same app twice: the aspect is idempotent because it computes the new path from the construct path, never
    from the metadata it wrote.
15. `Template.from_stack` omits path metadata unless `aws:cdk:enable-path-metadata` is true; the tests set it (the siblings'
    Log recorded why earlier tests never saw the difference).

## Gate B decisions for the owner

Recommendations are marked. Each is a question only the owner answers; nothing is built until they are recorded in the Log.

| # | Decision | Options | Recommendation |
| --- | --- | --- | --- |
| G1 | Offer `construct_path` on `LambdaObservability` at all, rather than only fix the 104 differences in the product | A. The option, same shape as `SplitKey` and `DomainEvents`. B. A product side allowlist of 104 entries. C. A normaliser in the product's gate. | **A**. B and C break the zero diff program rule and hide future path differences (E6, and the reason `split-key-construct-path` gave). |
| G2 | Does `hand_built` cover the dashboard | A. Alarms and the default dashboard. B. Alarms only. | **A**. The product passes `dashboard=False`, but a consumer of the default dashboard would otherwise need an allowlist entry per construct. |
| G3 | Share the aspect and validation with `DomainEvents` | A. One internal module used by both, `DomainEvents` output unchanged and pinned. B. Copy the code into `lambda_observability`. | **A**. B is technical debt by the repository rule. Cost: a refactor of a published construct's source, contained by the 2.6.0 `DomainEvents` snapshot. |
| G4 | `hand_built` with `no_alarms_reason` and `dashboard=False` (nothing owned) | A. Accept as a no-op. B. Refuse. | **A**. Nothing can go wrong, and a parametrised call keeps working. |
| G5 | A `dashboard_construct_id` option | A. Not now. B. Add it. | **A**. The measurement has no dashboard row; add it when a product shows one. |
| G6 | Release | A. No version bump here; one later minor with the other pending changes. B. A patch or its own minor now. | **A**, as asked. A patch is wrong (a new public option and a new refusal are a minor). |
| G7 | Corner case and security reviews (tasks 3.4) | A. Required before archive. B. Waived. | **A**. The last change recorded them as not produced because the reviewer agents were missing; do not repeat that. |

### Owner only items (exact list)
1. Approve or change G1 to G7 and record the answers in the Log (task 5.1).
2. Run the version bump and the release of the shared minor (task 5.2); this change does not bump `__version__`.
3. Merge and archive this change (task 5.3), and the order relative to the other pending changes.
4. Decide, in the product, to adopt the option after the pin, and the `CDKMetadata` `Analytics` string (out of scope here).
5. Run `scripts/infra_diff.py` in tx-platform with the released version and the empty allowlist, and report any remaining
   difference (task 5.4); the library does not hold the product's templates.

## Log

Built.

- 2026-12-11, owner decisions, Gate B: G1 to G7 approved as recommended, all option A. G1 the option (not an allowlist or a
  normaliser). G2 `hand_built` covers the default dashboard. G3 one internal module shared with `DomainEvents`
  (`cdk_auto_platform.utils.construct_path`), `DomainEvents` output pinned. G4 `hand_built` with `no_alarms_reason` and
  `dashboard=False` is an accepted no-op. G5 no `dashboard_construct_id`. G6 no version bump and no release here; one later
  minor with the other pending changes. G7 independent corner case and security reviews are required before archive.

- 2026-12-11, drafting: reading `observability.py` showed the dashboard is created under `self` with the fixed id
  `Dashboard`, so the default dashboard reports a path the option must cover (decision 3), although the measured product
  does not use it. Reading `domain_events.py` showed that the aspect and the collision validation are private to that
  module, hence decision 4. The build environment had no `aws-cdk-lib`, so no synth was run; every CDK behaviour claim
  above is inherited from the sibling tests and is re-proved by task 1.2.
- 2026-12-11, build: the construct id is registered by `super().__init__`, so `construct_path` is validated before it; a
  refusal leaves no child in the scope (the other options of this construct still validate after it, as in 2.6.0). The
  `lambda_observability` package had no `__init__.py`; adding one that exports `LambdaObservability` and
  `LambdaObservabilityConstructPath` keeps `...lambda_observability.observability` importable. The dashboard logical id
  carries the construct id (`ObsDashboard...` against `Dashboard...`) exactly as the alarms do, so an adopter needs `Default`
  for the dashboard too; the option does not change it.
- 2026-12-11, build: the shared validation keeps the `DomainEvents` rule that the instance whose path sorts first reports a
  shared collision. A `nested` rival that sorts first would therefore hide the report of a `hand_built` instance; this is the
  published `DomainEvents` behaviour, kept so its messages stay equal, and it is left to the independent corner case review
  (task 3.4).
- 2026-12-11, build: on aws-cdk-lib 2.235.1 three tests unrelated to this change fail on unchanged main
  (`tests/composition/test_refusals.py` authorizer message, `tests/cqrs_functions` role test, `tests/kms/test_split_key.py`
  `ECC_NIST_EDWARDS25519` key spec, which that CDK does not know). They pass on 2.278.0. Everything this change adds passes on
  both, and the fixture templates (nested and hand built) hash equal on both. Task 4.1 stays open for that reason.
- 2026-12-11, release: version 2.7.0 shipped (tag 2.7.0 on the workflow bump commit e45560f, `__version__` 2.6.0 before it, PyPI lists 2.7.0, read 2026-12-11), so task 5.2 is ticked and `construct_path` is documented "since 2.7.0" in `docs/lambda-observability.md`. This change did not bump the version. No CHANGELOG exists in the repository. The security report `security/2.6.md` still says "unreleased, next minor"; it is bound to tree 8705b038 and is left as written. Tasks 3.4 (16 PASS corner case reports, 16 PASS security verdicts, awaiting the parent merge review), 4.1, 5.3 (waits for 5.4) and 5.4 (owner step in tx-platform) stay open.
