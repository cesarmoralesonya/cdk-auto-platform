# System map: composable infrastructure architectures

Source: `01` to `04` and `06` of this folder. Date: 2026-12-10. Gate B pending.

## Placement
Level: module of the existing platform `cdk-auto-platform`, delivered as eleven new changes, plus adoption changes in
iden-q (created after each release). Archetype: shared library and infrastructure foundation. Reference architecture:
none applies to the library itself; it realises synchronous CQRS and event driven CQRS for its consumers
(`03-architecture-fit.md`). Rules that decided: level rule 2 (the library already owns the declarations), archetype
table rows "shared library" and "infrastructure foundation".

## Pieces
| ID | Name | Level | Archetype | Reference architecture | Repository | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| P0a | `scope-github-oidc-trust` (proposed earlier, 2.0.0) | module | infrastructure | library rules | `cdk-auto-platform` (existing) | none |
| P0b | `add-deterministic-references` (proposed earlier) | module | shared library | library rules | existing | none |
| P0c | `add-lambda-build-context` (proposed earlier) | module | shared library | library rules | existing | none |
| P0d | `add-lambda-observability` (proposed earlier) | module | shared library | library rules | existing | none |
| P0e | `add-split-key-construct` (proposed earlier) | module | shared library | library rules | existing | none |
| P1 | `model-serverless-auth` | module | shared library | library rules | existing | none |
| P2 | `report-serverless-limits-at-synth` | module | shared library | library rules | existing | none |
| P3 | `add-serverless-stack-layout` | module | infrastructure | library rules | existing | P0b |
| P4 | `add-rest-api-package` | module | shared library | realises both CQRS styles | existing | P1, P3 |
| P5 | `add-cognito-authorizer` | module | shared library | same | existing | P1, P4 |
| P6 | `add-lambda-authorizer` | module | shared library | same | existing | P1, P4 |
| P7 | `add-usage-plans` | module | shared library | same | existing | P1, P4, P6 |
| P8 | `add-cqrs-functions-package` | module | shared library | same | existing | P3, P0b, P0c |
| P9 | `add-domain-events-package` | module | shared library | event driven CQRS | existing | P3 |
| P10 | `add-static-site-hosting` | module | infrastructure | none needed (client hosting is infrastructure) | existing | P3 |
| P11 | `add-serverless-composition` | module | shared library | both | existing | P1 to P10 except P5 and P7 optional per cell, all for the matrix |
| A1.. | adoption changes in iden-q, one per released package | change | infrastructure | event driven CQRS | `iden-q-tx-platform` (existing) | the matching release; `new`: created after each release, **not generated now** |
| X | xtellaris | none | none | none | `xtellaris-platform` | **read only**; findings in `06-findings-xtellaris.md` |

No piece needs a new repository. No piece is blocked for lack of a reference architecture.

## Diagram
```mermaid
flowchart LR
  P1[model-serverless-auth] --> P4[rest-api]
  P0b[deterministic-references] --> P3[stack-layout]
  P3 --> P4
  P3 --> P8[cqrs-functions]
  P0b --> P8
  P0c[lambda-build-context] --> P8
  P3 --> P9[domain-events]
  P3 --> P10[static-site]
  P4 --> P5[cognito-authorizer]
  P4 --> P6[lambda-authorizer]
  P6 --> P7[usage-plans]
  P4 --> P7
  P2[limits-report] --> P11
  P5 --> P11[composition: 6 cells]
  P6 --> P11
  P7 --> P11
  P8 --> P11
  P9 --> P11
  P11 --> A[adoption in iden-q, zero diff]
  P0a[oidc-trust] -.independent.-> A
```

## Changes in build order
| Order | OpenSpec change | Piece | Why this order |
| --- | --- | --- | --- |
| 1 | `model-serverless-auth` | P1 | **First of the series.** The shared concern (identity) comes before the pieces that use it, it has no dependency and ships alone; every later construct imports it |
| 1 (parallel) | `scope-github-oidc-trust` | P0a | Independent and a live exposure (any repository on GitHub can assume the role); not part of the series but worth doing at the same time |
| 2 | `add-deterministic-references` | P0b | Unblocks the layout and the functions package |
| 2 (parallel) | `report-serverless-limits-at-synth` | P2 | Independent; the composition calls it |
| 3 | `add-serverless-stack-layout` | P3 | The iden-q distribution applied (Q2) before any package lands in a stack |
| 4 | `add-rest-api-package` | P4 | Needs the model and the layout; every mechanism plugs into it |
| 5 | `add-lambda-authorizer`, then `add-cognito-authorizer` | P6, P5 | Both after P4; the request authorizer first because usage plans' preferred key source needs it |
| 6 | `add-usage-plans` | P7 | After P4 and P6 |
| 7 | `add-lambda-build-context` | P0c | Needed by the functions package |
| 8 | `add-cqrs-functions-package` | P8 | The largest extraction, after the spike inside it; after P3, P0b, P0c |
| 9 | `add-domain-events-package` | P9 | After the layout; independent of the API |
| 10 | `add-static-site-hosting` | P10 | Independent leaf, any time after P3 |
| 11 | `add-lambda-observability`, `add-split-key-construct` | P0d, P0e | Independent; opt in constructs the packages document |
| 12 | `add-serverless-composition` | P11 | After everything it composes; delivers the six cell matrix |
| 13 | adoption changes in iden-q | A1.. | One per released package, each with a zero diff and the pinned inventory test (Q8) |

The interchangeability matrix of the owner (S3) is **complete after order 12**. The two cells that exist today
(synchronous with Cognito, event driven with the request authorizer) can be assembled by hand after order 6.

## Cross cutting decisions
| Concern | Decision | Record |
| --- | --- | --- |
| Authentication | One row per caller kind below | `04-auth-fit.md` |
| Tenancy | Not infrastructure: claims through the authorizer context; the library never reads a tenant id from a request | `04-auth-fit.md`, abuse table |
| Observability | `add-lambda-observability` plus API and queue alarms in their packages, all opt in | `02-nonfunctional.md` |
| Cost guardrails | Required throttles, bounded retries, the limits report at synth | `02-nonfunctional.md`, P2 |
| Compatibility | Every adoption is a zero diff; ids are parameters | `03-architecture-fit.md` D6 |

| Caller | Mechanism | Skill that builds it | Change that carries it |
| --- | --- | --- | --- |
| End user (browser, app) | `cognito` or `custom-authorizer` (the consumer chooses) | `auth-cognito`, `auth-custom-authorizer` | P5, P6 |
| Service of the estate | `custom-authorizer + usage-plan` (key source authorizer) | `auth-custom-authorizer`, `auth-usage-plans` | P6, P7 |
| External partner middleware | `custom-authorizer + usage-plan` (key source authorizer or header) | same | P6, P7 |
| Public route | `public` | `auth-implementation` | P4 (the public list) |

## Not decided
| Item | Recommended default |
| --- | --- |
| Re-laying out the existing ECS stacks to the iden-q split ("toda la librería", Q2) | Not in this series: a breaking change to every ECS consumer. Apply the convention to new stacks now, and open a separate discovery when an ECS consumer asks |
| Whether `public` also needs a construct | No: a route list on the API |
| The reading of Q4 ("reusando la arquitectura asíncrona y por eventos"): middlewares enter through the event driven architecture | As written in `04-auth-fit.md`; correct it if you meant that middlewares themselves are event consumers |
| `email` and the secure bucket are not extracted (native CDK, ladder) | Not extracted; override if you want them as pugs |
| The authorizer fail mode of iden-q (fail open on a table blip) as a library parameter | A parameter with no default (rule A6); iden-q passes its current value |
