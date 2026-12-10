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
