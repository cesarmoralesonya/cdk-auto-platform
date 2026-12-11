# Serverless limits report

`report_serverless_limits(scope, assumptions)` prints, at synth, where serverless stops being the cheapest and which
account limits a serverless blueprint inherits. It adds one information annotation to the construct tree and never
changes the template.

```python
from cdk_auto_platform.models.limits.serverless_limits import ServerlessAssumptions
from cdk_auto_platform.packages.serverless_limits.report import report_serverless_limits

report_serverless_limits(stack, ServerlessAssumptions(monthly_active_users=200_000))
```

Every figure is printed next to its assumption, so nobody reads an assumption as a measurement. A product with its own
workload passes its own `ServerlessAssumptions`; the defaults are the reference workload below.

## The envelope of a declared workload

`report_serverless_limits` prints a reference workload. A stack that carries its own numbers declares them as a
`ServerlessWorkload` and calls `report_serverless_envelope(scope, workload)`, or passes `workload=` to
`ServerlessPlatformBuilder.build` (which then prints the envelope instead of the reference report; passing both is
refused). The template does not change.

```python
from cdk_auto_platform.models.limits.serverless_workload import (
    AuthorizerProfile, FixedMonthlyLine, FunctionProfile, Mechanism, ServerlessWorkload,
)
from cdk_auto_platform.packages.serverless_limits.envelope_report import report_serverless_envelope

workload = ServerlessWorkload(
    users=1_000_000,
    requests_per_user_per_month=100,
    peak_requests_per_second=1_000,
    burst_requests_per_second=1_000,
    command=FunctionProfile(duration_ms=150, memory_mb=2048),
    authorizer=AuthorizerProfile(duration_ms=20, memory_mb=256, cache_ttl_seconds=0),
    mechanism=Mechanism.CUSTOM_AUTHORIZER,
    concurrency_budget=800,
    fixed_monthly_lines=(FixedMonthlyLine("streams", 37),),  # the product's own lines; the library declares none
)
report_serverless_envelope(stack, workload)
```

Nothing is defaulted. A missing or non positive value is refused by field name. The figures above are the assumptions
of `docs/discovery/reference-architecture-closure/02-nonfunctional.md`, not measurements, and the report prints them as
such. Every request is assumed to run one command profile: a heavy endpoint (a slow hash, a post quantum signature)
declares a second workload, otherwise the average hides it.

### What the report does

| Declared value against its limit | Result |
| --- | --- |
| Under 80 percent | counted in the one information annotation |
| 80 percent up to and including 100 percent | one warning annotation naming the limit, the declared value and the limit |
| Above 100 percent | `ValueError` at synth naming each limit, the declared value and the limit, unless `raised_limits` names it |

A refusal is raised before anything is added to the scope, and the builder removes the stacks it created, so the app is
left as it was. `raised_limits` is a tuple of `RaisedLimit(limit, value, reason)`: the value must be above the recorded
one and the reason must not be blank. A limit the source says cannot be raised (the burst, the API keys, the authorizer
cache maximum, the partition limits) cannot be declared raised, because a declaration does not change AWS.

The binding limit is the highest percentage (the first in the table below on a tie). For a limit that grows with load
the report also prints the requests per second and the users it implies at the same profile; that is linear and assumes
the same profile at higher volume. The integration timeout, key counts and cache TTL do not grow with users, so no user
count is printed for them.

Concurrency is the peak per second times the seconds of the command function plus the authorizer. The authorizer counts
on every request when its cache TTL is 0, and only for the declared `cache_miss_share` otherwise (its cost is scaled the
same way); the annotation says which. `concurrency_budget` is the share of the account concurrency the API path may use
(left out, the account limit is used); a budget above the account limit is refused unless the account limit is declared
raised.

### Limits checked

Each row pairs one constant with one unit; a test asserts the pairs.

| Key | Declared value | Constant | Unit | Raisable |
| --- | --- | --- | --- | --- |
| `api_gateway_rate` | peak per second | `apigw_rest_throttle_rate_default` | requests per second | yes |
| `api_gateway_burst` | burst per second | `apigw_rest_throttle_burst_default` | requests per second | no |
| `lambda_concurrency` | peak times seconds per request | `lambda_concurrency_default` (or the budget) | concurrent executions | yes |
| `integration_timeout` | command duration | `apigw_integration_timeout_default` | milliseconds | yes |
| `api_keys` | declared keys | `apigw_api_keys_per_region` | API keys | no |
| `usage_plans` | declared plans | `apigw_usage_plans_per_region` | usage plans | no |
| `plans_per_key` | declared plans per key | `apigw_usage_plans_per_api_key` | usage plans | no |
| `authorizer_cache_ttl` | cache TTL, when above 0 | `apigw_authorizer_cache_ttl_max` | seconds | no |
| `dynamodb_hot_partition_writes` | hottest key writes per second, when declared | `dynamodb_partition_write_units` | write units per second | no |

The key rows apply only to the `custom-authorizer+usage-plan` mechanism. The limits are those of a default Region: a
newer Region with the lower API Gateway constants (`apigw_rest_throttle_rate_new_region`,
`apigw_rest_throttle_burst_new_region`) is not evaluated, and a limit the account has had lowered is not known to the
library. The payload limit (`apigw_payload_max`) is not checked because the workload declares no payload size.

### Cost lines follow the mechanism

| Mechanism | Lines |
| --- | --- |
| `cognito-essentials` | request path, `cognito_identity` at `cognito_essentials_price_per_mau` above `cognito_essentials_free_mau` |
| `cognito-plus` | request path, `cognito_identity` at `cognito_plus_price_per_mau`, no free allowance |
| `custom-authorizer` | request path with the authorizer line, no identity line |
| `custom-authorizer+usage-plan` | as `custom-authorizer`, plus the key limits above (no price is recorded for usage plans) |

The request path is `apigw_rest_price_per_million_requests`, the command and authorizer functions
(`lambda_price_per_million_requests` plus duration times memory times `lambda_price_per_gb_second_x86`) and one read and
one write (`dynamodb_on_demand_price_per_million_reads` and `dynamodb_on_demand_price_per_million_writes`). Fixed monthly
lines are added with their names and never defaulted: at low volume they, not requests, can be the bill. A Cognito
workload may leave `authorizer` out when it has no Lambda authorizer; a custom authorizer workload may not.

### Worked figures

For the workload in the example (1,000,000 users at 100 requests, command 150 ms at 2048 MB, authorizer 20 ms at 256 MB
with no cache, budget 800, peak 1,000 per second) the figures follow from the constants above:

| Line | Value | Constants |
| --- | --- | --- |
| Command function | $5.20 per million requests | `lambda_price_per_million_requests`, `lambda_price_per_gb_second_x86` |
| API Gateway, authorizer, DynamoDB read and write | $3.50 + $0.28 + $0.75 per million | `apigw_rest_price_per_million_requests`, the Lambda pair, the two DynamoDB prices |
| Request path | $9.73 per million, $973 per month at 100 million requests | all of the above |
| Concurrency at the peak | 1,000 x (0.150 + 0.020) = 170 of 800 | `lambda_concurrency_default` is the account limit, the budget is declared |
| Binding limit | Lambda concurrency, about 4,706 requests per second, about 4.7 million users | the budget over the seconds per request |
| First warning | 3,765 requests per second (concurrency) before 4,000 (burst) | 80 percent of 800 and of `apigw_rest_throttle_burst_default` |
| Same workload on the 512 MB reference profile | $5.98 per million | understates this workload by 38 percent |

A test pins each of these figures to the constants.

### The refresh task and the stale message

The constants are read on 2026-12-10 and kept for 180 days (`STALE_AFTER_DAYS`). The refresh task is **due 2027-05-25**,
owned by the owner of this library: re-read every source URL, follow "How to refresh" below and publish a minor
release. The envelope report's stale warning names the constant, the date it was read, its source and this task.

The first stale warning is on **2027-06-09**, the day a constant read on 2026-12-10 is 181 days old: the rule warns above
180 days, and day 180 (2027-06-08) does not warn. The approved change text says 2027-06-08; the rule and its tests
(`tests/limits`) are unchanged and decide, and the refresh task date is before either. `cdk synth --strict` fails on the
warning from that day, which is intended.

## Method

The constants live in `cdk_auto_platform.models.limits.serverless_limits`. Each one has a unit, an https source URL and
the date it was read, and a constant without them is refused when the module loads. Nothing is fetched at synth: a
network call would make a build depend on a price API. A release refreshes the constants.

Request path, per million authenticated command requests (`request_cost_per_million`):

| Line | Per million requests |
| --- | --- |
| API Gateway REST (`apigw_rest_price_per_million_requests`) | $3.50 |
| Command function, 150 ms at 512 MB, plus request fee | $1.45 |
| Authorizer function, 20 ms at 256 MB, no cache, plus request fee | $0.28 |
| DynamoDB, one read unit and one write unit | $0.75 |
| Total | $5.98 |

Function cost is the request fee plus duration in seconds times memory in GB times
`lambda_price_per_gb_second_x86`. At 100 million requests per month (1,000,000 users at 100 requests each) the request
path costs $598.

Identity (`identity_cost_per_month`): Cognito Essentials is the monthly active users above 10,000 times $0.015, so
$14,850 per month at 1,000,000 users. Plus has no free allowance and costs $0.020 per user, $20,000. The identity line
decides the bill, not the request path.

Crossover (`crossover_million_requests`): two Fargate tasks of 1 vCPU and 2 GB cost
2 x (0.04048 + 2 x 0.004445) x 730 = $72.08 per month, compute only. Dividing by $5.98 per million gives about
12 million requests per month. Above that volume a container alternative is cheaper on compute alone, and the figure
rises once a load balancer is added, whose price was not verified. Whether one task serves 4.6 requests per second is an
assumption to measure.

## Account limits printed

API Gateway REST 10,000 requests per second steady and 5,000 burst per Region (some newer Regions start at 2,500 and
1,250), payload 10 MB, 10,000 API keys per account per Region (not adjustable: above that a second account or a
different mechanism is needed), 300 usage plans, authorizer cache at most 3,600 s, and Lambda 1,000 concurrent executions
per Region (a new account may start lower). The constants also record the DynamoDB partition limits (3,000 read and
1,000 write units per second) and the integration timeout (29,000 ms; the page now lists it as adjustable for Regional
and private APIs).

## Every constant

| Constant | Value and unit | State on its read date |
| --- | --- | --- |
| `apigw_rest_price_per_million_requests` | 3.5 USD per million requests, first 333 million | re-read |
| `lambda_price_per_million_requests` | 0.2 USD per million requests | re-read |
| `lambda_price_per_gb_second_x86` | 1.66667e-05 USD per GB second, x86 | re-read |
| `dynamodb_on_demand_price_per_million_reads` | 0.125 USD per million read request units | re-read |
| `dynamodb_on_demand_price_per_million_writes` | 0.625 USD per million write request units | re-read |
| `sqs_standard_price_per_million_requests` | 0.4 USD per million requests | carried over, not re-read |
| `cognito_essentials_price_per_mau` | 0.015 USD per monthly active user above the free allowance | re-read |
| `cognito_plus_price_per_mau` | 0.02 USD per monthly active user | re-read |
| `cognito_essentials_free_mau` | 10,000 monthly active users, Lite and Essentials | re-read |
| `fargate_price_per_vcpu_hour_x86` | 0.04048 USD per vCPU hour, us-east-1 Linux x86 | carried over, not re-read |
| `fargate_price_per_gb_hour_x86` | 0.004445 USD per GB hour, us-east-1 Linux x86 | carried over, not re-read |
| `apigw_rest_throttle_rate_default` | 10,000 requests per second steady per Region, adjustable | re-read |
| `apigw_rest_throttle_burst_default` | 5,000 requests per second burst per Region, not adjustable | re-read |
| `apigw_rest_throttle_rate_new_region` | 2,500 requests per second steady in some newer Regions | re-read |
| `apigw_rest_throttle_burst_new_region` | 1,250 requests per second burst in some newer Regions | re-read |
| `apigw_payload_max` | 10 megabytes, not adjustable | re-read |
| `apigw_integration_timeout_default` | 29,000 milliseconds; the page lists it as adjustable for Regional and private APIs | re-read |
| `apigw_usage_plans_per_region` | 300 usage plans per Region | re-read |
| `apigw_usage_plans_per_api_key` | 10 usage plans per API key | re-read |
| `apigw_api_keys_per_region` | 10,000 API keys per account per Region, not adjustable | re-read |
| `apigw_authorizer_cache_ttl_max` | 3,600 seconds, cannot be increased | carried over, not re-read |
| `lambda_concurrency_default` | 1,000 concurrent executions per Region, adjustable | re-read |
| `dynamodb_partition_read_units` | 3,000 read units per second per partition | carried over, not re-read |
| `dynamodb_partition_write_units` | 1,000 write units per second per partition | carried over, not re-read |

A test fails when a constant is missing from this table. The report names the carried constants at synth and marks the
figures that depend on them, so a reader can tell a re-read figure from a carried one.

## Not verified

Not carried by any constant, so check the live page: the SNS publish price, the Application Load Balancer price, the
Fargate Arm price, the per API authorizer quota, the SQS maximum retention, the Cognito Lite price breakpoints, and
whether usage plans carry a charge of their own.

Carried from `docs/discovery/composable-reference-architectures/02-nonfunctional.md` without a fresh read of the page
(the page text could not be retrieved or did not show the value on the 2026-12-10 re-read): the SQS price, the
authorizer cache maximum, the DynamoDB partition limits. Each such constant has a `note` saying so. The Fargate rates
come from AWS blogs and not from the pricing page.

## Staleness

A constant read more than 180 days before synth adds one warning annotation that names the constant, its date and its
source. `cdk synth --strict` treats the warning as a failure, which is intended: a stale price is a wrong answer. A
consumer acknowledges it knowingly or updates the library.

## How to refresh

1. Re-read each source URL of the constants listed in `SERVERLESS_LIMIT_CONSTANTS`.
2. Update the value and set `READ_ON` (or the individual date) to the day you read it.
3. Run `python -m pytest tests/limits`; the figures test asserts the documented $5.98, $14,850 and 12 million.
4. Update the figures in this page and publish a minor release.
