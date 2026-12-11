## Context

Evidence: the measurement of library 2.5.0 against the prod `ObservabilityStack` of `iden-q-tx-platform`, reported by
the parent session on 2026-12-11 (not re-measured here), and the Log of `add-lambda-observability-options`, which read
`observability_stack/infrastructure.py` at commit 71ec590 (2026-12-11). This change is a draft: no code is built until
the owner approves it.

Figures used, each with its unit, source and read date:

| Figure | Value | Source | Read |
| --- | --- | --- | --- |
| Imported functions in the prod template | 52 functions | tx-platform step 5 measurement, via parent session | 2026-12-11 |
| Alarms compared and equal on id, name, threshold, dimensions, period, statistic, missing data, action | 104 alarms (52 x 2 kinds) | same | 2026-12-11 |
| Product alarm threshold and period | 1 count, 5 minutes, 1 evaluation period | Log of `add-lambda-observability-options` | 2026-12-11 |
| Dashboard logical id, product and library | `dashboardC616E8C4` and `Dashboard9E4231ED` | same measurement | 2026-12-11 |
| Longest alarm name | 255 characters | CloudWatch `PutMetricAlarm` API reference, AlarmName | 2026-12-11 |
| Longest alarm description | 1024 characters | CloudWatch `PutMetricAlarm` API reference, AlarmDescription | 2026-12-11 |
| Longest `no_alarms_reason` | 200 characters | a library choice, no external source: long enough for a sentence, short enough for a synth line | n/a |
| CDK versions to compare | aws-cdk-lib 2.235.1 (tx-platform pin) and 2.278.0 (library test run) | measurement brief; the options change Log | 2026-12-11 |

## Consistency with earlier decisions

Nothing below reopens a Gate B decision (`docs/discovery/reference-architecture-closure/03-decisions.md`):

- E6: options whose defaults keep today's output, each reproducing the product's output when set. Every option here
  follows it, and hardening stays a separate flag.
- E5: product specific content is a parameter, never a default. The product's API widget and p99 Duration are product
  specific, so the library gets no widgets for them (decision 3).
- E3 sets the precedent for a declaration with a reason ("a raised quota is declared with a reason, never assumed");
  decision 4 reuses that shape for the absence of alarms.
- E7 (one accepted difference, the narrower poller grant) is untouched: this change adds no allowlist entry, and the
  goal is a zero diff.
- E8, E9 and E10 are not touched. The proof of "no infra change" stays the `Infra Diff` of the pin bump pull request.

Decisions of `add-lambda-observability-options` kept: defaults equal the published output (its decision 1), explicit
validated lists (its decision 2) and a callable rather than a format string (its decision 3). One line of its threat
model is extended, not reversed: it said an option that turns off every alarm is refused. `alarm_kinds=[]` is still
refused; the only way in is the explicit, reasoned mode below.

## Decisions

### 1. Every new option defaults to the exact 2.5.0 behaviour
Rejected: changing the default description or dashboard to be closer to the product. A published version is forever, and
the library's own text and dashboard are somebody else's alarms and pages.

### 2. `alarm_description`: a callable, resolved before anything is created
Signature `(function name, kind) -> str`, the same order as `alarm_name`. The result must be a string that is not
blank and has at most 1024 characters. It is resolved in the existing plan step, so a refusal leaves no partial tree.
Rejected: a format string (cannot express a product's text, same reason as decision 3 of the options change); a mapping
from kind to text (cannot carry the function name); the argument order `(kind, function key)` that the request
mentioned: `alarm_name` already takes `(function name, kind)`, and two callables with opposite orders would be a trap
for the one caller who uses both (owner question 1). Descriptions may repeat, so there is no collision rule.

### 3. Dashboard: `dashboard: bool = True`; with `False` the product owns its dashboard
Options compared:

| Option | Logical id and name | Widgets | Surface the library keeps forever | Verdict |
| --- | --- | --- | --- | --- |
| A. `dashboard=False` | Product's own, unchanged (`dashboardC616E8C4` and its name) | Product's own, including the API widget | One boolean | **Chosen** |
| B. Dashboard construct id and name parameters | Matches if the id is `dashboard` under `Default` | Library widgets replace the product's: the API widget and p99 Duration disappear, so the diff is not zero and monitoring is lost | Two strings | Rejected |
| C. A widgets builder callable | Needs B as well | Product's, through a callable receiving the functions and period | Two strings plus a callable whose signature is frozen | Rejected |

Why A: the product's dashboard is one product concern (an API widget the library cannot know, p99 Duration, per
function Invocations) and today it already lives in product code with the right id and name. A leaves it exactly
there, so there is no named resource replacement and no widget regression. B only fixes the identity and still
changes the body, losing a widget. C is A plus an indirection: the product would write the same widgets, inside a
callable, to put them in a dashboard it could have created itself, and the library would have to keep the callable's
inputs stable. It also pulls product widgets toward the library, against E5. Rejected too: a `Dashboard` removal by
default, which is a breaking change for every consumer that reads `obs.dashboard`.

Detail: with `dashboard=False`, `self.dashboard` is `None`; `dashboard_name` with it raises (a name needs a
dashboard); the construct id `Dashboard` is no longer reserved for alarm ids (nothing uses it). Without a dashboard the
timeout annotation has no consumer, so a function needs a timeout only when the `Duration` kind is requested, the rule
2.5.0 already has.

### 4. No alarms: `no_alarms_reason`, explicit, reasoned and visible
`alarm_kinds=[]` keeps raising; its message gains one sentence naming `no_alarms_reason`. The mode is a separate
keyword so an empty list from a bug (a filter that matched nothing) can never reach it.

Rules, all at construct time:
- the reason is a literal string, not blank after trimming, at most 200 characters; an unresolved token is refused
  because it cannot be shown at synth;
- it refuses to combine with `alarm_kinds`, `alarm_ids`, `alarm_name`, `alarm_description` and `alarm_topic`: each
  would configure alarms that do not exist, an ambiguous call;
- `functions` is still validated (empty list, duplicates), so a typo cannot hide behind the mode;
- `alarms` maps each function key to an empty list, so a caller that indexes it does not break;
- the reason is surfaced three ways: a warning annotation on the construct (`cdk synth` prints it as
  `[Warning at /Stack/Default] ...`), construct metadata `cdk-auto-platform:no-alarms-reason`, and the attribute
  `no_alarms_reason`. The template is not touched, so the mode adds no resource and no tag;
- the dashboard is independent: left at its default it is created (dev can keep a dashboard), with `False` the
  construct creates nothing and only records the declaration, which keeps product code identical across environments.

Why a warning and not info: dropping alarms is a cost decision that a reviewer should see in CI logs. A warning fails
`cdk synth --strict`, but tx-platform does not use `--strict` (E8 recorded the grep of its workflows and `deploy.sh`)
and the mode is new, so no existing synth is affected (owner question 3).

Rejected: allowing `alarm_kinds=[]` (silent, the exact failure the fail-closed rule forbids); a boolean `no_alarms=True`
(no reason, so no audit trail); the library reading the environment name (it cannot know which environment is
production, and a product name or stage list would put product knowledge in the library, E5); not instantiating the
construct in dev (invisible in the synth output and in the diff of the template). Residual risk: a reason can be
junk text, and the dev setting can be copied to prod. The library cannot judge either; the controls are that the
reason is reviewed in the pull request, printed on every synth and recorded in metadata.

### 5. Imported function key and the `Default` id: documented and pinned, not fixed
`from_function_name` gives an unresolved name, so the library keys on the construct id; with a literal ARN
(`from_function_arn`) the dimension is the literal name. Fixing the key (parsing the ARN or the name token) would
change the construct id, hence the logical id, of every existing consumer that imports by name: a breaking change for a
convenience. The construct id `Default` adds no segment to the logical id (CDK hides it), which is why the product's
ids match. Both go in `docs/lambda-observability.md` with the adoption recipe and each is covered by a test, so the
behaviour cannot move silently. Rejected: a key derivation fix; a new `function_keys` option (more surface for a
caveat the doc can state).

### 6. One minor release
2.5.0 to 2.6.0: new optional parameters, defaults unchanged. The release workflow runs it after the owner approves the
build; releases stay serialised by the owner. It is shared with `add-domain-events-construct-path` (pull request 64):
both add optional parameters with unchanged defaults, so one minor release carries both, or whichever is approved. Step 5 of tx-platform stays unticked until a release containing this
change is pinned there.

## Edge cases the measurement may have missed

| # | Edge case | Handling |
| --- | --- | --- |
| 1 | Alarm id collisions: two kinds or functions resolving to one construct id, an id equal to `Dashboard` while the dashboard exists, an id equal to `Default` | The first two are already refused by `_plan`. `Dashboard` stays reserved only while the dashboard exists (decision 3). An alarm id `Default` under the construct id `Default` leaves an empty id and CDK raises its own error; not refused: 2.5.0 accepts it (task 2.4 was removed, see the Log) and a test pins that |
| 2 | Alarm name collisions with product alarms (`api-5xx`, `passphrase-spray`, `api-latency`) or with a second `LambdaObservability` | The library checks one construct only; CloudWatch alarm names are unique per Region, so a clash fails at deploy. Documented; the fixture includes the three product alarms to prove no id or name clash with the measured shape |
| 3 | Tags: stack-level `Tags.of()` apply to library alarms like product ones; the dashboard resource takes no tags | Task 4.3 compares the `Tags` property of the 104 alarms in the fixture; the library adds none itself |
| 4 | Literal ARN with a deploy time token (region or account from the stack) makes the dimension an expression, not a literal | Documented in the adoption recipe: build the ARN from literals when the product's template has literals |
| 5 | `AlarmDescription` over 1024 characters or blank | Refused at construct time (decision 2) |
| 6 | The 2.5.0 wheel on aws-cdk-lib 2.235.1 against 2.278.0 | Measured as evidence on a small fixture, see the Log; task 4.2 repeats it with the full fixture and gates the release |
| 7 | `alarm_topic` given together with the no alarms mode | Refused (decision 4): a topic with no alarms is a configuration error |
| 8 | A caller reads `obs.dashboard` | Stays a dashboard by default; `None` only with `dashboard=False`, typed `Optional` and documented |
| 9 | A stack left with no resource by `dashboard=False` plus the mode | The construct is a declaration only; a stack that is otherwise empty would fail in CloudFormation, which is the caller's stack, noted in the doc |
| 10 | OK actions and alarm actions order | Out of scope; the product has the alarm action only and it already matches |

## Threat model

Assets: the alarms that page on a failure and the dashboard people read during an incident.
Abuse and failure: silencing every alarm (refused except through the reasoned mode, which is loud), a copy of the dev
setting into prod (visible warning on every synth, reviewable reason; residual risk accepted and named), a description
used as an injection into a notification (it is a plain string passed to CloudFormation, not interpreted; the product
owns the text and the limit is 1024 characters), a dashboard replaced by accident (only `dashboard=False` or the
default, never an implicit change). No new permission, no data plane access.

## Operations

Rollback: stop passing the options; default output equals 2.5.0. Post check: synth of the fixture with no option equals
the snapshot, and the adopter's `Infra Diff` shows no alarm or dashboard replacement. The warning of the mode is the
runtime signal that a stack has no alarms on purpose.

## Migration plan

Land, release 2.6.0, then tx-platform raises its pin in its own pull request, sets `alarm_description`,
`dashboard=False`, `alarm_kinds`, `alarm_ids`, `alarm_name`, construct id `Default` and, in dev only,
`no_alarms_reason`, and compares the `Infra Diff`. Before the pin, nothing changes for anyone.

## Risks and trade-offs

Each option widens the surface the library keeps stable; three small ones are added and no builder is. Choosing A
means the library offers no help with the product dashboard, which is the intent.

## Open questions for the owner

1. `alarm_description` argument order: `(function name, kind)` like `alarm_name` (recommended) or `(kind, function key)` as in the request.
2. Dashboard: option A, `dashboard=False` (recommended), or B or C.
3. `no_alarms_reason` surfaced as a warning (recommended) or as info only.
4. Pin the imported-function key and the `Default` id as documented caveats (recommended) or change the key at the cost of a breaking change.
5. Allow `no_alarms_reason` with `dashboard=False`, creating nothing (recommended, identical product code per environment) or refuse that combination.
6. Version 2.6.0 minor, released by the workflow after approval.

## Log

Draft. Entries are added while the build runs; each task writes what it taught that this design did not say.

- 2026-12-11, drafting: the 2.5.0 source was read (`observability.py`): `_plan` already resolves ids and names before
  creating anything, so the description joins that step. `alarm_name` takes `(function name, kind)`, which is why
  decision 2 differs from the request. The `Dashboard` id is reserved in `_plan` unconditionally, which decision 3
  must relax.
- 2026-12-11, probe for edge case 6 (evidence only, no code of the library changed): the 2.5.0 source was synthesised
  with `PYTHONPATH=src` in two clean virtual environments, one with aws-cdk-lib 2.235.1 and one with 2.278.0, on a
  fixture of one function imported from a literal ARN and one imported with `from_function_name`, construct id
  `Default`, kinds `Errors` and `Throttles`, an SNS topic. The two templates are byte identical (6687 bytes each). Seen
  in them: the literal ARN gives the literal `FunctionName` dimension; `from_function_name` gives an ARN derived
  `Fn::Select` expression and the key is the construct id; the logical ids carry no `Default` segment
  (`txprodauthcommandsErrorsB63684D7`). Not measured: the full 52 function product shape, the product dashboard, tags;
  tasks 1.2, 4.2 and 4.3 cover them.

- 2026-12-11, Gate B answers (task 5.1): the owner approved every recommendation of the design. (1) `alarm_description`
  takes `(function name, kind)`, like `alarm_name`. (2) `dashboard=False`; the product keeps its own dashboard and the
  `Dashboard` construct id is released when it is `False`. (3) `no_alarms_reason` is a literal, non blank text of at most
  200 characters, shown as a synth warning plus construct metadata, refused with `alarm_kinds`, `alarm_ids`,
  `alarm_name`, `alarm_description` and `alarm_topic`; `alarm_kinds=[]` still raises. (4) The imported function key
  behaviour is documented and pinned by tests, not changed. (5) `no_alarms_reason` may combine with `dashboard=False`.
  (6) Minor bump 2.5.0 to 2.6.0 later, by the release workflow, not by the build.
- 2026-12-11, build, tests first: 61 of the 65 new tests failed on the unchanged source for the right reason (an
  unexpected keyword argument, or the missing refusal); the four that passed are the caveat pins and the default
  snapshot, which is what they must do on unchanged keying code.
- 2026-12-11, `empty alarm_ids` counts as given: the mode refuses `alarm_ids={}` and `alarm_kinds=[]` too (the test is
  `is not None`), so a filter that matched nothing cannot slip in next to a reason. The design said "refuses to
  combine"; this pins that an empty value is still a value.
- 2026-12-11, task 2.4 removed: the independent security review measured that origin/main accepts the construct id
  `Default` with the alarm id `Default` and synthesises an alarm with the logical id `Resource` (CDK hides `Default` but
  not the L1 child `Resource`). The refusal would have broken the rule that defaults keep 2.5.0 behaviour and its message
  was false, so it was removed with its tests, and a test pins the 2.5.0 behaviour. The design said the id leaves an empty
  logical id; the measurement says it does not.
- 2026-12-11, `no_alarms_reason` refuses control characters (`str.isprintable()` is false): a newline could forge a
  second line in the synth output. Fail closed, inside the approved spirit of decision 4.
- 2026-12-11, matrix (task 4.2): the whole suite passes on aws-cdk-lib 2.278.0 (1239 passed) and on 2.235.1 (1236
  passed, 3 failed). The 3 failures are the same 3 as on the unchanged main (measured before the first edit):
  `test_an_authorizer_function_built_in_another_stack_is_refused_not_exported`,
  `test_role_with_no_hook_holds_only_logs_and_read_on_the_declared_table` and
  `test_every_allowed_spec_is_supported_by_the_pinned_cdk[ECC_NIST_EDWARDS25519]`. The default template, the template
  with options at their defaults and every alarm of the product shaped fixture are byte identical on both versions.
  One difference exists and is outside the library: the product's own `AWS::CloudWatch::Dashboard` takes the stack tag
  (`Tags`) on 2.278.0 and not on 2.235.1. This corrects edge case 3 ("the dashboard resource takes no tags"): that
  holds on 2.235.1 only. The library creates no dashboard in that shape, so the adopter's `Infra Diff` is the place to
  see it when the pin moves to a newer aws-cdk-lib.
- 2026-12-11, tags (task 4.3): the `Tags` property, `AlarmActions` and `TreatMissingData` of the fixture alarms equal
  those of the same alarms created directly in the stack (whole resource equality, with a stack tag applied).
- 2026-12-11, task 4.5 is not done. The agents `ltzvf-engineering:corner-case-hunter` and
  `ltzvf-engineering:security-reviewer` are not available in the build session (the plugin is not installed), and the
  reports must not be written by the builder. The `corner-cases/` and `security/` folders are therefore absent and task
  4.5 stays unticked until the parent session runs the independent reviewers.
- 2026-12-11, the version is still 2.5.0 in this change; tasks 5.2 to 5.4 belong to the release workflow and the
  tx-platform pin.

- 2026-12-11, housekeeping after the release: library 2.6.0 is released (tag 2.6.0, PyPI lists 2.6.0), so task 5.2 is ticked. The change stays active: it is not archived while any task is open (see tasks.md for each reason).
