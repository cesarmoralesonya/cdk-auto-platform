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

## Cost

Each alarm is a flat monthly charge. At the standard alarm price of $0.10 per alarm per month and 10 free alarms,
27 functions (81 alarms) cost about $7.10 per month. A function costs $0.30 per month. The dashboard is billed
separately (3 dashboards are free per account). Check the current price on the CloudWatch pricing page before relying
on these figures.

## Quota

The CloudWatch quotas pages list 200 Metrics Insights alarms and 15,000 PromQL alarms per Region, neither of which
applies to these alarms. They do not state the standard alarm quota per Region, so read it in the Service Quotas
console (service code `monitoring`) before covering hundreds of functions in one Region.
