# Non functional analysis: composable infrastructure architectures

Source: `01-functional.md` (validated 2026-12-10). Date of every limit and price below: **2026-12-10**, read from the
provider pages cited. Premise (Q11): the architecture is serverless and scales from zero to about a million users,
the owner accepts the per request premium, and the library must **say so at synth** (C12).

What is being analysed is not one system but the **ceiling of the blueprints the library will offer**: a consumer
inherits these limits when it picks the serverless blueprint. So the numbers describe a reference workload, marked
`assumed` where the owner has not stated them, and each is a question at Gate B.

## Quality attributes

| Attribute | Value | Source | Consequence for the design |
| --- | --- | --- | --- |
| Scale ceiling | 1,000,000 monthly active users, 100 requests per user per month, so 100 million requests per month, 38.6 requests per second on average | premise (stated) for users; requests per user **assumed** | Under every account limit below by more than two orders of magnitude |
| Peak | 1,000 requests per second burst, 100 sustained | **assumed** | Needs no quota increase; see the limits table |
| Request mix | Command path: 150 ms at 512 MB; authorizer: 20 ms at 256 MB; one DynamoDB read and one write | **assumed** | Drives the cost model; each construct exposes memory and timeout as parameters, no default hides a number |
| Latency | An authorizer with no cache adds one function invocation per request | iden-q code (cache 0, no identity sources) | Cache TTL is a parameter; the library documents that a cached allow outlives a revocation by the TTL |
| Availability | Fail closed. An authorizer that cannot decide refuses. A fail open is a named parameter with a bound and a reason beside it (iden-q has one such place, for a DynamoDB blip) | `CLAUDE.md` of the library and of iden-q | The mode is explicit in the construct signature; there is no default |
| Compatibility | A published version is forever: logical ids and properties are API | `openspec/config.yaml` | Every extraction ships with a synth diff of zero against the product (Q8) |
| Security | Missing identity configuration makes synth fail; a method with no authorization and not declared public fails synth | `04-auth-fit.md`, finding in xtellaris | An aspect enforces it on every API the library builds |
| Cost visibility | Each blueprint documents where serverless stops being the cheapest and prints it at synth (Q11) | owner | Constants carry value, source and the date read; synth warns when the date is older than the budget in the design |
| Operability | An alarm and a dashboard per function (change `add-lambda-observability`), a 5xx and a 429 alarm per API, a DLQ depth alarm per queue | existing proposals, iden-q observability stack | Added to the packages that create the resources; opt in |
| Data and privacy | The library stores no data and no personal data. A key value never appears in a template | `auth-usage-plans` | Guard test over the synthesised template |
| Cost ceiling | **Not stated.** The model below gives the figure; the owner sets the alarm | | Q at Gate B |

## Serverless limits verified for today

| Limit | Value | Where read | Stays under at the ceiling? |
| --- | --- | --- | --- |
| API Gateway REST, account throttle per Region | 10,000 requests per second steady, burst 5,000; the rate is adjustable, the burst is not; some newer Regions start at 2,500 and 1,250 | [General Reference, API Gateway](https://docs.aws.amazon.com/general/latest/gr/apigateway.html) | Yes (1,000 peak). Say in the docs that a new Region can start lower |
| API Gateway REST payload | 10 MB, not adjustable | same | Yes for command and query bodies; documented |
| API Gateway REST integration timeout | 50 ms to 29 s for Regional APIs; raising it may reduce the Region throttle quota | [REST quotas](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-execution-service-limits-table.html) | Yes; any operation longer than 29 s must be asynchronous (event driven architecture) |
| Usage plans per Region | 300; each API key may sit in 10 plans | General Reference, API Gateway | Yes: a handful of tiers |
| API keys per account per Region | 10,000, **not adjustable** | General Reference, API Gateway | Yes for middlewares (tens to thousands). Above 10,000 keys a second account or a different mechanism is needed; written in the docs |
| Plan throttle settings per stage in a plan | 20, adjustable | General Reference, API Gateway | Yes |
| Authorizer result cache | default 300 s, **maximum 3,600 s, cannot be increased**; 0 disables; identity sources are the cache key; caching needs a policy that covers every method | [Lambda authorizers](https://docs.aws.amazon.com/apigateway/latest/developerguide/configure-api-gateway-lambda-authorization-with-console.html) | Yes; the iden-q choice (0, no identity sources) is a valid parameter value, with its cost documented |
| Lambda concurrency per Region | 1,000 default, adjustable; each function can add 1,000 environments every 10 s | [Lambda quotas](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html) | Yes: 1,000 concurrent at 150 ms is about 6,667 requests per second, above the 5,000 burst. A new account may start lower; documented |
| DynamoDB per partition | 3,000 read units and 1,000 write units per second, on demand or provisioned; table default 40,000 each | [Troubleshooting on demand](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottlingOnDemand.html), [Quotas](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ServiceQuotas.html) | Yes at 100 sustained writes per second. A hot key above 1,000 writes per second throttles; the table components already expose key choice |
| SQS standard | 1 to 10 messages and at most 1 MiB per request; each 64 KB chunk billed as a request | [SQS pricing](https://aws.amazon.com/sqs/pricing/) | Yes |
| Cognito free allowance | 10,000 monthly active users (Lite and Essentials), federated users 50; Plus none | [Cognito pricing](https://aws.amazon.com/cognito/pricing/) | See cost: it is the dominant line |

**Not verified today** (so the docs say "check the live page" and no constant carries them): the SNS publish price, the
Application Load Balancer price, the Fargate Arm price, the per API authorizer quota, the SQS maximum retention, the
Cognito Lite tier price breakpoints (the page text was ambiguous), and whether usage plans carry a charge of their own
(none was found). The statement that usage plans exist only on REST APIs comes from the `auth-usage-plans` skill and was
not re-read in the provider documentation.

## Cost model

Prices read 2026-12-10: API Gateway REST $3.50 per million for the first 333 million requests ([pricing](https://aws.amazon.com/api-gateway/pricing/));
Lambda $0.20 per million requests and $0.0000166667 per GB second on x86 ([pricing](https://aws.amazon.com/lambda/pricing/));
DynamoDB on demand $0.125 per million read units and $0.625 per million write units ([pricing](https://aws.amazon.com/dynamodb/pricing/));
SQS standard $0.40 per million requests; Cognito Essentials $0.015 and Plus $0.020 per monthly active user above the free allowance.

| Line of one authenticated command request | Per million requests |
| --- | --- |
| API Gateway REST | $3.50 |
| Command function (150 ms, 512 MB) plus request fee | $1.45 |
| Authorizer function, no cache (20 ms, 256 MB) plus request fee | $0.28 |
| DynamoDB (one read unit, one write unit) | $0.75 |
| **Total** | **$5.98** |

| Volume per month | Requests per second (average) | Serverless request cost |
| --- | --- | --- |
| 10 million | 3.9 | $60 |
| 100 million (the ceiling) | 38.6 | $598 |
| 333 million | 128 | $1,992 |
| 1 billion | 386 | about $5,980 before tiering (the price drops to $2.80 per million for API Gateway above 333 million) |

**The identity line decides the bill.** Cognito Essentials at one million monthly active users is (1,000,000 minus
10,000) times $0.015, **$14,850 per month**, and Plus is $20,000, against $598 for the whole request path at 100 million
requests. A custom authorizer costs $0.28 per million requests, about $28 per month at the same volume, and leaves the
sign in, recovery and MFA to build. This is a finding for `04-auth-fit.md` and one more reason the mechanism must be
swappable (the owner's point in S3). Lite tier pricing could change the comparison and was not read reliably.

**Crossover.** Two Fargate tasks of 1 vCPU and 2 GB cost 2 x (0.04048 + 2 x 0.004445) x 730 = **$72 per month**
([Fargate rates from AWS blogs, us-east-1 Linux x86, not from the pricing page](https://aws.amazon.com/ecs/pricing/)), without a load balancer, whose price was not
verified. Dividing by $5.98 per million gives **12 million requests per month** (about 4.6 requests per second on
average) as the volume above which a container alternative is cheaper on compute alone, and the figure rises once the
load balancer is added. Whether a task serves 4.6 requests per second is an **assumption to measure**, not a fact.
Re-evaluate on the date in the constants, or when a consumer's volume passes 10 million requests per month.

## Guardrails that keep a bug from becoming a bill

1. A stage throttle and a per route throttle on every API the library builds (iden-q already does both), as required parameters.
2. A budget alarm is the consumer's, but the library prints, at synth, the cost per million requests and the identity
   cost of the chosen mechanism (C12), so the choice is visible before deploy.
3. Retries are bounded: every queue declares a `maxReceiveCount` and a dead letter queue, every consumer a reserved
   concurrency or an explicit statement that it has none.
4. No unbounded recursion: a function that publishes to the topic it consumes is a documented anti pattern with a test.
5. Authorizer cache TTL has no default, so a cost or a revocation trade is never silent.

## Assumed numbers (each one is a question at Gate B)

| ID | Number | Value | Why it matters |
| --- | --- | --- | --- |
| N1 | Requests per user per month | 100 | Moves the ceiling from 100 million requests; at 1,000 the bill is ten times larger |
| N2 | Peak and burst | 100 sustained, 1,000 burst per second | Decides whether a quota increase is documented as required |
| N3 | Command function profile | 150 ms, 512 MB | Duration is the second line of the cost |
| N4 | Authorizer profile | 20 ms, 256 MB, cache 0 | The cost of choosing no cache |
| N5 | Freshness of the numbers printed at synth | warn after 180 days | A stale price is a wrong answer to an auditor |
| N6 | Budget | none stated | Needed for the alarm value in the docs |
