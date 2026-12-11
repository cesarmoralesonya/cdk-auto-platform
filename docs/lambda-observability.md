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
| `dashboard_name` | generated | Name of the dashboard. |

Missing data is treated as not breaching, so a function that is simply not invoked does not fire.

## Reproducing a deployed set of alarms

Three options let the construct reproduce alarms that already exist, so adopting it changes nothing in a deployed
account. Each default keeps the output of 2.4.0: a test asserts that the template built without the options equals the
2.4.0 template byte for byte.

| Option | Default | Meaning |
|---|---|---|
| `alarm_kinds` | all three: `Errors`, `Throttles`, `Duration` | The kinds to create for every function. Case sensitive. At least one is required: an empty list raises and says so. An unknown kind (`latency`, `errors`) raises and lists the valid kinds. A kind listed twice, or a bare string such as `"Errors"`, raises. Order does not matter; alarms are always created in the order `Errors`, `Throttles`, `Duration`. |
| `alarm_ids` | `{function name}-{kind}` | A mapping from a kind to its construct id. A string is a suffix, so `{"Throttles": "throttled"}` gives `alpha-throttled`. A callable receives the function name and returns the whole id, so a product can strip a prefix. A kind that is not in `alarm_kinds`, or an unknown kind, raises. A blank id, a non string id, an id used twice or the id `Dashboard` raises naming both users. |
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
name, and the alarm description is the library's own; neither is an option.

Renaming an alarm that is already deployed makes CloudFormation replace it, and the alarm history starts again. Pass the
names that are deployed, and compare the `AWS::CloudWatch::Alarm` resources in the diff before deploying.

## Cost

Each alarm is a flat monthly charge. At the standard alarm price of $0.10 per alarm per month and 10 free alarms,
27 functions (81 alarms) cost about $7.10 per month. A function costs $0.30 per month. The dashboard is billed
separately (3 dashboards are free per account). Check the current price on the CloudWatch pricing page before relying
on these figures.

## Quota

The CloudWatch quotas pages list 200 Metrics Insights alarms and 15,000 PromQL alarms per Region, neither of which
applies to these alarms. They do not state the standard alarm quota per Region, so read it in the Service Quotas
console (service code `monitoring`) before covering hundreds of functions in one Region.
