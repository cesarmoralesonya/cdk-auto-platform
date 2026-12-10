# Architecture fit: composable infrastructure architectures

Source: `01-functional.md` (validated) and `02-nonfunctional.md`. Date: 2026-12-10. All decisions are proposals until Gate B.

## Placement

| Axis | Decision | Deciding rule |
| --- | --- | --- |
| Level | **Module** of the existing platform `cdk-auto-platform`, delivered as a series of changes; plus one adoption **change** in iden-q. Nothing new in xtellaris (Q10, Q12) | Level rule 2: the library already owns the declarations (`models`, `modules`, `packages`, `stacks`) and the blueprint; a new repository would duplicate its source of truth |
| Archetype | **Shared library** (the constructs) and **infrastructure foundation** (the stack layout) | A library is versioned, not deployed; its own OpenSpec rules apply, not CQRS |
| Reference architecture | The library is not a CQRS service, so neither reference architecture is applied **to it**. It **realises** both for its consumers: synchronous CQRS and event driven CQRS | `architecture-fit` section 2: shared library and infrastructure rows are "out of this skill" |

No piece is blocked for lack of a reference architecture. Web hosting (the xtellaris CloudFront and S3 stack) is
infrastructure for a client, not a client, so it is covered as a construct.

## What a synchronous and an event driven stack need

Read from the two products on 2026-12-10, names generalised.

| Concern | Synchronous | Event driven | Shared construct (new unless noted) |
| --- | --- | --- | --- |
| Persistence | tables | tables | `dynamodb_tables` (exists, 1.1.0) |
| Compute | one function per command and per query | the same, plus consumers and scheduled sweeps | `cqrs_functions`, `scheduled_function` |
| API | REST API, proxy routes per feature | the same: accept, acknowledge, emit | `rest_api` |
| Messaging | none required | topic, queues with filters, dead letter queues | `domain_events` |
| Authentication | any | any | `AuthSpec` and one construct per mechanism |
| Metering | optional | optional | `usage_plan` |
| Observability | alarms and dashboard per function and API | plus dead letter queue depth | `add-lambda-observability` (proposed) plus package alarms |
| Edge and hosting | optional | optional | `static_site` |

The two styles differ only in whether the **messaging** concern exists. Authentication is a separate axis, which is what
makes "a synchronous stack with a Lambda authorizer and an event driven one with Cognito" a configuration and not a fork.

## Interchangeability matrix (the acceptance of S3)

Every cell must synthesise, pass the auth guard and keep its logical ids stable across versions.

| Style x authentication | `cognito` | `custom-authorizer` | `custom-authorizer + usage-plan` |
| --- | --- | --- | --- |
| Synchronous | xtellaris today | **new** | **new** |
| Event driven | **new** | iden-q today | **new** (the middleware shape, Q4, which also applies to the synchronous row) |

Two cells exist today, four are new. A test builds all six from one fixture and fails if a cell stops synthesising.

## Decisions (each with the alternative rejected)

| ID | Decision | Rejected alternative |
| --- | --- | --- |
| D1 | Style and authentication are two independent inputs of the builder | Two fixed products ("synchronous with Cognito", "event driven with authorizer"): the owner asked for the crossing |
| D2 | The REST API construct takes an authorization strategy object and **refuses to build without one** | Boolean flags per mechanism, or the xtellaris behaviour of skipping the authorizer with a printed warning |
| D3 | A catalogue of single purpose constructs first, a builder on top (Q2) | A builder only: it would hide the parts the owner wants to mount "como se quiera" |
| D4 | The stack split follows iden-q: one base stack per concern (`persistence`, `messaging`, `compute`, `api`, `observability`), dependency order `messaging` then `database`, `compute` after both, `api` after `compute`, observability independent; `cicd` and `ci_runner` stay hand deployed, outside the builder | One stack for everything (the retired iden-q `TxPlatformStack`); or exports between stacks (blocked by `docs/stack-pattern.md`) |
| D5 | Extraction is generic only (Q7). Product behaviour attaches through a **hook** the construct calls per function (a callable that receives the function and the feature), so the Stripe, token MAC, mesh and web push grants stay in iden-q | Plug in classes per product feature; or extract everything and add product names to the library |
| D6 | Adoption keeps every logical id by taking the construct id as a parameter with the old id as the caller's value, proved by the zero diff gate (Q8) | Renaming to the library's ids and accepting replacements |
| D7 | REST API, not HTTP API, because usage plans exist only on REST APIs (skill statement, not re-read) and both products use REST | HTTP API, cheaper per request, no usage plans |
| D8 | xtellaris is read only. Its artifacts become library constructs and its findings become requirements and `06-findings-xtellaris.md` (Q10) | A fix PR or an adoption change there |
| D9 | The layout rule applies to the whole library as a convention and a guard test for new stacks. The existing ECS stacks (`core_stack`, `shared_stack`) are **not** re-laid out in this series | Re-laying out the ECS blueprint now: a breaking change to every ECS consumer with no owner request behind it beyond "toda la librería" (see Not decided) |

## Pieces

Reusable parts are listed beside what is **not** extracted, with the line counts read on 2026-12-10.

| Source | Reusable (goes to the library) | Stays in the product |
| --- | --- | --- |
| iden-q `api_gateway` (858 lines) | stage and per route throttles, gateway responses with CORS, request authorizer, proxy enrollment, permission collapse | the route lists, the throttle numbers, the public route list |
| iden-q `core_services` (1,406 lines) | feature site, command and query function factory, environment injection, table grant helpers, scheduled sweeps | about 35 grant helpers: Stripe, token MAC, mesh stream, web push, Cost Explorer, vault blob, subscription limits |
| iden-q `domain_events` (472 lines) | topic, queues, dead letter queues, filters, consumer event sources | the event names and their consumers |
| iden-q `messaging_stack`, `database_stack`, `compute_stack`, `api_gateway_stack`, `observability_stack` | the five stack bases and the dependency order | what each stack contains |
| iden-q `email` (64 lines) | nothing: one `EmailIdentity` and a hosted zone, native CDK (ladder) | domain names |
| iden-q `token_mac_key` (92), `quota_token_key` (152) | already covered by the proposed `add-split-key-construct` | key names and uses |
| xtellaris `api_gateway` (374 lines) | Cognito user pool authorizer, public feature lists (as a parameter) | the lists and the pool id |
| xtellaris `web_ingress` (174 lines) | CloudFront, S3 origin, Route 53 record | the domain and the cache rules |
| xtellaris `scheduled_jobs` (113 lines) | **nothing new**: `CronTrigger` and `LambdaPug` already exist in the library | the jobs |
| xtellaris `storage` (83), `persistence` (63) | tables are already `dynamodb_tables`; the bucket is one CDK bucket with three security arguments, so no construct (ladder: native platform feature) | bucket names and keys |
| xtellaris `blockchain_integration`, `email_campaigns` | **nothing**: product specific | all of it |
| new to both | `AuthSpec` model, usage plans, the auth guard aspect, synth limits report | |

## Risks and the cheapest check for each

| Risk | Cheapest check |
| --- | --- |
| An extraction changes a logical id and CloudFormation replaces a table or a function | iden-q already has `scripts/infra_diff.py` and the pinned inventory; run both on every adoption pull request |
| The hook design (D5) leaves iden-q's 35 grants awkward to attach | Spike as the first task of `add-cqrs-functions-package`: express three real helpers (a secret read, a table read, a stream put) through the hook before generalising |
| The authorizer with no identity sources cannot be modelled by a strategy that assumes a header | The `custom-authorizer` construct takes identity sources as a parameter, empty allowed; test the iden-q shape |
| Usage plans on `{proxy+}` give coarse limits | Documented in the usage plan construct; per route override parameter |
| Printed prices go stale | Constants carry `read_on`; synth warns after 180 days (N5) |
| Scope: thirteen constructs is a year of work | The build order delivers the interchangeability matrix after change 8; the rest is independently useful |
