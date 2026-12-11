# Lambda observability

`cdk_auto_platform.packages.lambda_observability` creates, per function, an errors alarm, a throttles alarm and a
duration alarm, plus one dashboard for all of them. It is opt in: nothing is created unless you instantiate it, and
the functions are never modified (tracing included).

```python
from cdk_auto_platform.packages.lambda_observability.observability import LambdaObservability

LambdaObservability(self, "Observability", functions=[api_fn, worker_fn], alarm_topic=topic)
```

Put it in a stack of its own. Three alarms per function would push a function stack toward the 500 resource limit of
a template.

## Parameters and defaults

| Parameter | Default | Meaning |
|---|---|---|
| `functions` | required | The functions to cover. An empty list raises ("nothing to monitor"). Two functions with the same name raise and name the duplicate. |
| `errors_threshold` | 1 | Errors summed over one period at or above this value fire the alarm. Must be greater than 0. |
| `throttles_threshold` | 1 | Same for throttles. |
| `duration_ratio` | 0.8 | The duration alarm fires when the maximum duration reaches this share of the function timeout. Greater than 0, at most 1. |
| `period` | 5 minutes | Length of one evaluation period. |
| `evaluation_periods` | 1 | Consecutive breaching periods before the alarm fires. |
| `timeouts` | none | Timeout per function, keyed by function name, or by construct id when the function has no explicit name. Needed for imported functions, which do not expose their timeout; without it the construct raises. |
| `alarm_topic` | none | An SNS topic wired as the alarm action. Without it the alarms only change state. Paging and routing belong to the topic you own. |
| `dashboard_name` | generated | Name of the dashboard. Refused with `dashboard=False`, because a name needs a dashboard. |

Missing data is treated as not breaching, so a function that is simply not invoked does not fire.

## Reproducing a deployed set of alarms

Three options, introduced in 2.5.0, let the construct reproduce alarms that already exist, so adopting it changes nothing in a deployed
account. Each default keeps the output of 2.4.0: a test asserts that the template built without the options equals the
2.4.0 template byte for byte.

| Option | Default | Meaning |
|---|---|---|
| `alarm_kinds` | all three: `Errors`, `Throttles`, `Duration` | The kinds to create for every function. Case sensitive. At least one is required: an empty list raises and says so. An unknown kind (`latency`, `errors`) raises and lists the valid kinds. A kind listed twice, or a bare string such as `"Errors"`, raises. Order does not matter; alarms are always created in the order `Errors`, `Throttles`, `Duration`. |
| `alarm_ids` | `{function name}-{kind}` | A mapping from a kind to its construct id. A string is a suffix, so `{"Throttles": "throttled"}` gives `alpha-throttled`. A callable receives the function name and returns the whole id, so a product can strip a prefix. A kind that is not in `alarm_kinds`, or an unknown kind, raises. A blank id, a non string id, an id used twice or the id `Dashboard` (while the dashboard exists) raises naming both users. |
| `alarm_name` | none (CloudFormation generates the name) | A function taking the function name and the kind and returning the alarm name. The name must be a string that is not blank, at most 255 characters (the CloudWatch limit) and not used by another alarm of the construct; a collision raises naming both alarms. |

```python
LambdaObservability(
    self,
    "Observability",
    functions=functions,
    timeouts=timeouts,
    alarm_kinds=["Errors", "Throttles"],
    alarm_ids={"Errors": lambda name: f"{short(name)}-errors", "Throttles": lambda name: f"{short(name)}-throttled"},
    alarm_name=lambda name, kind: f"{name}-{'throttled' if kind == 'Throttles' else 'errors'}",
)
```

The one rule: an option never silences an alarm kind without naming it. `alarm_kinds` is the only way to drop a kind,
and it lists the kinds that stay.

Without the `Duration` kind a function does not need a timeout: an imported function can be covered without `timeouts`,
and its dashboard widget simply has no timeout line. With `Duration` the timeout rules above apply unchanged.

Names and ids are resolved before any alarm is created, so a refusal leaves no partial construct tree. A name that
contains a deploy time token (for example the region) cannot be measured or compared at synth, so only blank and
identical token strings are caught there.

The construct id is not the CloudFormation logical id. The logical id is built from the whole construct path, so it
includes the id you gave `LambdaObservability` and a hash, and an alarm that sat directly in a stack before will get a
different logical id. To keep a deployed logical id, pin it from the caller with
`obs.alarms[function_name][i].node.default_child.override_logical_id("<deployed id>")`; without that, CloudFormation
replaces the alarm, and a replacement of an alarm with a fixed name fails because the name is already taken.

An imported function (`Function.from_function_name`) is identified by its construct id, because it exposes no name at
synth. Give it its full function name as the construct id when the alarm name function should receive that name. Its
metrics are also built from the function ARN, so the alarm dimension is a CloudFormation expression, not the literal
name, and the alarm description is the library's own unless you pass `alarm_description` (below).

Renaming an alarm that is already deployed makes CloudFormation replace it, and the alarm history starts again. Pass the
names that are deployed, and compare the `AWS::CloudWatch::Alarm` resources in the diff before deploying.

## Matching a product's own output

Three more options, all introduced in 2.6.0 (the three above were introduced in 2.5.0), let the construct reproduce the
output of a product that already deploys its own alarms. Each default keeps the output of 2.5.0: a test asserts that the template built without them, and with each at its default
value, equals the 2.4.0 template byte for byte.

| Option | Default | Meaning |
|---|---|---|
| `alarm_description` (since 2.6.0) | none (the library text `{kind} for the Lambda function {function name}`) | A function taking the function name and the kind, in that order like `alarm_name`, and returning the description. It must be a string that is not blank and has at most 1024 characters (CloudWatch `PutMetricAlarm`, `AlarmDescription`, read 2026-12-11). A value that is not callable raises. Descriptions may repeat. Every description is resolved before any alarm is created. |
| `dashboard` (since 2.6.0) | `True` | `True` creates the dashboard with the construct id `Dashboard`, as before. `dashboard=False` creates no dashboard, `obs.dashboard` is `None`, `dashboard_name` is refused with it and the id `Dashboard` is free for an alarm. Use it when the product keeps its own dashboard (an API widget, p99 Duration) in its own code; the library offers no widgets builder. A value that is not a boolean raises. |
| `no_alarms_reason` (since 2.6.0) | none | The one explicit way to create no alarms. A literal text, not blank, on one line with no control character (a newline could forge a second synth line), of at most 200 characters (a library choice: one sentence that fits a synth line). Every function is still validated, `alarms` maps each function name to an empty list, and the reason is printed as a warning in the synth output (`[Warning at /Stack/Obs] ...`), kept in the construct metadata `cdk-auto-platform:no-alarms-reason` and exposed as `obs.no_alarms_reason`. It cannot be combined with `alarm_kinds`, `alarm_ids`, `alarm_name`, `alarm_description` or `alarm_topic`; an empty `alarm_kinds` keeps raising and its message names this option. It may be combined with `dashboard=False`, in which case the construct creates nothing and only records the declaration. |

```python
LambdaObservability(
    self,
    "Default",
    functions=imported_functions,
    alarm_kinds=["Errors", "Throttles"],
    alarm_description=lambda name, kind: f"{kind} alarm for {name}",
    alarm_topic=topic,
    dashboard=False,
)

# An environment with zero alarms by design:
LambdaObservability(self, "Default", functions=imported_functions, no_alarms_reason="dev: zero alarms, cost decision", dashboard=False)
```

### Numeric options with `no_alarms_reason`

Introduced in 2.6.0 with the option, and still the behaviour today: `errors_threshold`, `throttles_threshold`,
`duration_ratio`, `evaluation_periods` and `timeouts` are accepted when `no_alarms_reason` is given, but no alarm is
built from them, so their values change nothing in the template. They are not refused, unlike `alarm_kinds`,
`alarm_ids`, `alarm_name`, `alarm_description` and `alarm_topic`. They are still validated, so an invalid value raises
as it does without the reason: a threshold of 0 or less, a `duration_ratio` outside 0 to 1, `evaluation_periods` below 1,
`timeouts` naming a function that is not listed, and `timeouts` for a function that exposes its own timeout. Whether
they should be refused with the reason is an open decision of the owner; this section records what the code does now.

The warning fails `cdk synth --strict`. Only a stack that passes the reason is affected, and a reason can be copied from
dev to prod: the library cannot judge that, so the reason is reviewed in the pull request and printed on every synth.

### Adoption recipe and caveats

To adopt the construct with a zero diff against alarms that already exist:

- Use the construct id `Default`. CDK leaves a `Default` path component out of the logical id, so the alarm logical id
  is the one of an alarm created directly in the stack with the same alarm id. A test pins it. Any other construct id adds
  a segment and changes every logical id.
- Import each function from a literal ARN with `Function.from_function_arn`. The `FunctionName` dimension is then the
  literal name. With `Function.from_function_name` the name is unresolved at synth, so the key (used in ids, names and
  descriptions) is the construct id of the imported function and the dimension is an expression. A test pins both.
  The behaviour is documented, not changed, because a change of key would change the logical id of every consumer that
  imports by name. Build the ARN from literals when the deployed template has literals; a region or account taken from
  the stack is a deploy time token and makes the dimension an expression.
- Alarm names are unique per Region in CloudWatch. The library checks the names of its own alarms only, so a clash with
  an alarm of the product (`api-5xx`, for example) or of a second `LambdaObservability` fails at deploy.
- A stack whose only content is a construct with `no_alarms_reason` and `dashboard=False` has no resource, and
  CloudFormation refuses an empty template. That is the caller's stack to fill.
- Tags set with `Tags.of(stack)` apply to the library alarms like any other; the library adds none.

## Matching a hand built construct path

`Metadata.aws:cdk:path` records where a resource sits in the construct tree. An alarm created by `LambdaObservability`
reports `<stack>/<id>/<alarm id>/Resource`; the same alarm created directly in the stack reports
`<stack>/<alarm id>/Resource`. CloudFormation ignores `Metadata`, but a template diff gate counts every difference: the
measurement that motivated the option (a product adopting 2.6.0, `scripts/infra_diff.py` with an empty allowlist, read
2026-12-11) showed 104 differences, one path per function alarm, and nothing else besides the `CDKMetadata` `Analytics`
string.

| Option | Default | Meaning |
|---|---|---|
| `construct_path` (unreleased, next minor) | `"nested"` | `"nested"` is the 2.6.0 layout, byte for byte. `"hand_built"` reports every resource the construct owns without the `<id>` level: each alarm and the dashboard. Also accepts `LambdaObservabilityConstructPath`, exported from `cdk_auto_platform.packages.lambda_observability`. |

What `"hand_built"` does and does not do:

- It rewrites `Metadata.aws:cdk:path` only, through an aspect, so an alarm added under the construct after construction is
  covered too. No logical id, name, description, threshold, period, action or tag changes.
- It rewrites a path only where CDK already wrote one. With path metadata off (`aws:cdk:enable-path-metadata`), the
  template has no `Metadata` with or without the option.
- The dashboard is covered: it reports `<stack>/Dashboard/Resource`. With `dashboard=False` there is nothing to rewrite.
  The dashboard construct id stays `Dashboard`; there is no option to change it.
- It does not replace the rule of the construct id `Default`. `Default` hides the segment from the logical id and
  `"hand_built"` hides it from the path; adopting an existing set of alarms needs both. Any other id changes every
  logical id.
- `no_alarms_reason` with `dashboard=False` and `"hand_built"` is accepted and owns nothing, so there is nothing to
  rewrite.
- An unknown value, `None` or a value that is not text raises `ValueError` at construction, naming `'nested'` and
  `'hand_built'`, before any child is created.

Adoption recipe, with the options that reproduce the deployed alarms:

```python
LambdaObservability(
    self,
    "Default",
    functions=imported_functions,
    alarm_kinds=["Errors"],
    alarm_ids={"Errors": "errors"},
    dashboard=False,
    construct_path="hand_built",
)
```

Synth fails, naming the path, both owners and the ways out, when `"hand_built"` reports a path that another construct or
resource in the same scope already reports or owns. The usual causes: a `cloudwatch.Dashboard(stack, "Dashboard")` of
the product (pass `dashboard=False`), an alarm of the product with the same construct id, and a second
`LambdaObservability` in the same scope monitoring the same functions with the default alarm ids (give the second its
own `alarm_ids` and `dashboard=False`). Two `"hand_built"` instances are valid when every reported path is distinct. The
check is quiet when path metadata is off, because no path is reported then.

The `Analytics` string of the `CDKMetadata` resource differs whenever a template is built with another set of classes. It
is not a library option and stays the product's decision.

## Cost

Each alarm is a flat monthly charge. At the standard alarm price of $0.10 per alarm per month and 10 free alarms,
27 functions (81 alarms) cost about $7.10 per month. A function costs $0.30 per month. The dashboard is billed
separately (3 dashboards are free per account). Check the current price on the CloudWatch pricing page before relying
on these figures.

## Quota

The CloudWatch quotas pages list 200 Metrics Insights alarms and 15,000 PromQL alarms per Region, neither of which
applies to these alarms. They do not state the standard alarm quota per Region, so read it in the Service Quotas
console (service code `monitoring`) before covering hundreds of functions in one Region.
