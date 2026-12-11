# Gate B: numbers (envelope of spend and load)

Date: 2026-12-11. Constants are the ones of library 2.4.0 (read 2026-12-10, `models/limits/serverless_limits.py`). The
iden-q figures below are read from the repository; each says whether it is read, measured or assumed.

## What iden-q declares today (Q6, to confirm)
| Quantity | Value | State | Where |
| --- | --- | --- | --- |
| Command and query function | 2048 MB (512 MB in LOCAL), timeout 30 s | read | `core_services/infrastructure.py:683-693` |
| Authorizer | cache TTL 0, no identity sources, Lambda request authorizer | read (earlier discovery) | `api_gateway/infrastructure.py` |
| Concurrency budget for the API path | 800 of the 1,000 account slots (200 kept for the authorizer, consumers, background) | read, a test convention not an AWS setting | `docs/STRESS_TESTS.md:29` |
| Handler duration | 150 ms | **assumed** (library default; no measurement found: the stress document's output block is an example, not a result) | none |
| Users, requests per user | 1,000,000 and 100 | **assumed** (library defaults N1) | none |
| Peak | 1,000 requests per second | **assumed** (N2) | none |
| Heavy endpoints (Argon2id login, quantum crypto) | far above 150 ms | **not measured**; an envelope that averages them in is wrong | `docs/STRESS_TESTS.md` |
| Fixed monthly lines seen in dev | Kinesis 37 USD (two on-demand mesh streams, August 2026), Config 18, CloudWatch 11, Secrets 3 | read, dev account, not request driven | `docs/DEV_COST_PROGRAM.md:33-55` |

## The envelope for that workload (computed, not measured)
| Line | Value |
| --- | --- |
| Command function, 150 ms at 2048 MB plus request fee | 5.20 USD per million (the library default of 512 MB gives 1.45) |
| API Gateway, authorizer 20 ms at 256 MB, DynamoDB read and write | 3.50 + 0.28 + 0.75 USD per million |
| Request path total | **9.73 USD per million**, 973 USD per month at 100 million requests (the default profile says 598: using it for iden-q would understate the bill by 38%) |
| Identity | no Cognito line: the cost is the authorizer line; the library report prints Cognito 14,850 USD for every consumer today, which is wrong for iden-q |
| Concurrency | 170 concurrent at 1,000 requests per second; 800 slots cover about 4,700 requests per second |
| Warning at 80% | 3,765 requests per second (concurrency) before 4,000 (API Gateway burst) |
| First binding limit | **Lambda concurrency budget (about 4,700 requests per second)**, then API Gateway burst 5,000. Both are above the 1,000 assumed peak, so the stack is inside the declared envelope; a quota increase is needed beyond about 4,700 |
| Fixed lines | iden-q declares its own (Kinesis and the rest), because at low volume they, not requests, are the bill |

Reading for the owner: at the 1M user reference the request path is below 1,000 USD per month and no limit binds under
4,700 requests per second. What cannot be promised is not the user count but **heavy endpoints, burst above 5,000
requests per second, and more than 10,000 API keys**, and the synth must say so per declared workload.

## Numbers proposed for approval
| ID | Number | Value | Why |
| --- | --- | --- | --- |
| N7 | Warn threshold | 80% of a limit | Q5 |
| N8 | Refusal threshold | above 100% of a limit unless `raised_limits` names the limit, the new value and a reason | Q5, fail closed |
| N9 | Concurrency budget for the API path | a parameter, default the account limit; iden-q passes 800 | read in `STRESS_TESTS.md` |
| N10 | Staleness | 180 days kept (N5); first firing 2027-06-08; refresh task due 2027-05-25 | Q7 |
| N11 | Duration of heavy endpoints | a per endpoint profile is a field; iden-q must measure Argon2id login and quantum crypto before declaring them | otherwise averaged away |

## Limits that refuse (all from library constants, none new)
API Gateway burst 5,000 and rate 10,000 per second, payload 10 MB, integration timeout 29,000 ms, API keys 10,000,
usage plans 300, plans per key 10, authorizer cache 3,600 s, Lambda concurrency 1,000, DynamoDB hot partition 1,000
writes per second (only when the workload declares its hottest key rate).
