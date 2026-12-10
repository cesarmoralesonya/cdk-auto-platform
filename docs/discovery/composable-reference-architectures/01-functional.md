# Functional analysis: composable infrastructure architectures in cdk-auto-platform

Source: `00-transcript.md` (typed text, 2026-12-10), transcript reviewed: no, language: es
Validated: yes (owner answers of 2026-12-10, see below)
Follow-up of: `docs/discovery/iac-capability` (marketplace repository, patterns P1 to P5), which is not in this
environment and was not re-read. Five of its changes are already proposed here (`scope-github-oidc-trust`,
`add-deterministic-references`, `add-lambda-build-context`, `add-lambda-observability`, `add-split-key-construct`).

## Summary
The owner wants the infrastructure artifacts of the two reference architectures (iden-q and xtellaris) to live in
`cdk-auto-platform` as parts that can be assembled in any combination, so that the synchronous service architecture and
the event driven one no longer imply a fixed authentication choice. A new kind of authentication for serverless
middlewares (usage plans with API keys or certificates) is added, the possible authentication mechanisms are modelled,
and the `core_services` of `tx-platform` is brought down into reusable library components.

## Actors and goals
| Actor | Goal | Source |
| --- | --- | --- |
| Library owner (the person speaking) | Hold every infra artifact in one library and assemble stacks "como se quiera" | S1, S4 |
| Product team (iden-q, xtellaris and future products) | Pick an architecture style and an authentication mechanism independently | S3 |
| Serverless middleware (a service calling another, or a partner) | Be authenticated and metered with an API key or a certificate | S5 |
| Auditor / security reviewer (inferred) | Read the auth model and know which mechanism protects which caller | S6 |

## Capabilities
| ID | Capability | Source | Confidence |
| --- | --- | --- | --- |
| C1 | Move the infrastructure artifacts of the iden-q and xtellaris reference architectures into `cdk-auto-platform` | S1 | stated |
| C2 | Assemble a synchronous SOA stack | S2 | stated |
| C3 | Assemble an event driven SOA stack | S2 | stated |
| C4 | Components are interchangeable: a synchronous stack with a Lambda authorizer, and an event driven stack with Cognito ("y viceversa") | S3 | stated |
| C5 | Assemble the stacks freely from the library's artifacts | S4 | stated |
| C6 | A new authorization type for serverless middlewares: usage plans with API keys | S5 | stated |
| C7 | A new authorization type for serverless middlewares: certificates | S5 | stated, meaning unclear (Q3) |
| C8 | A model of the authentication that can exist (mechanisms, caller kinds, how they combine) | S6 | stated |
| C9 | Break the `core_services` of `tx-platform` into reusable components that follow the library's architecture | S7 | stated |
| C10 | xtellaris consumes the same components (its own `core_services` stops being a parallel copy) | S1 | inferred |
| C11 | iden-q consumes the components with no change to what is deployed | S7 | inferred |

## Business rules
| ID | Rule | Source |
| --- | --- | --- |
| R1 | The authentication mechanism is chosen independently of the architecture style | S3 |
| R2 | Components are assembled by the consumer; the library does not fix a combination | S4 |
| R3 | The library structure (models, modules, packages, stacks) decides where each reusable component goes | S7 |
| R4 | Nothing product specific lives in the library (inferred from the library's existing changes, "names, accounts, secrets are parameters") | inferred |

## Data
| Entity | Facts kept | Source |
| --- | --- | --- |
| Architecture style | `synchronous` or `event driven` | S2 |
| Authentication mechanism | Cognito, Lambda authorizer, usage plan with API key, certificate; others to model | S2, S5, S6 |
| Caller kind | Who calls and how they are identified (to model) | S6 |
| Blueprint (existing) | Today only the persistence mode, `single` or `multi` | existing code |
| Reusable component | A piece extracted from `core_services` | S7 |

## Integrations
| System | Direction | Source |
| --- | --- | --- |
| iden-q (`iden-q-tx-platform`) | Library to product, and product to library for the extraction | S1, S7 |
| xtellaris (`xtellaris-platform`) | Library to product, and product to library for the extraction | S1 |
| API Gateway, Cognito, Lambda authorizer | Provisioned by the library | S2, S5 |

## Constraints stated
None stated (no deadline, budget or regulation).

## Out of scope stated
None stated. Proposed in Assumptions below.

## Numbers heard
| Quantity | Value as understood | Source | Confirmed |
| --- | --- | --- | --- |
| Reference architectures | 2 (synchronous with Cognito, event driven with Lambda authorizer) | S2 | no |
| Interchange directions | 2 ("y viceversa") | S3 | no |
| New authorization types | 1 (usage plans), with 2 credential kinds (API key, certificate) | S5 | no |
| Users, requests per second, partner count, key count | none heard | | no |

## Verified against the repositories (not heard; evidence, not requirements)
Read on 2026-12-10 in the local checkouts. The graph was not used, so a file moved since is possible.

| Fact | Where |
| --- | --- |
| iden-q authenticates with a Lambda `RequestAuthorizer`, no identity sources and a result cache of 0 seconds, because the web token is an httpOnly cookie and the native app sends a header | `tx_platform_stack/api_gateway/infrastructure.py` (858 lines) |
| iden-q has a messaging stack (SQS, domain events) and a 1406 line `core_services` with about 35 product specific helpers (Stripe, token MAC, mesh stream, web push, Cost Explorer) | `core_services/infrastructure.py`, `messaging_stack/` |
| xtellaris authenticates with `CognitoUserPoolsAuthorizer`, 5 minute cache, pool id read from CDK context; it has its own 396 line `core_services` | `hybrid_platform_stack/api_gateway`, `core_services` |
| **xtellaris deploys with no authorizer at all (open access, a printed warning) when `user_pool_id` is missing** | `hybrid_platform_stack/api_gateway/infrastructure.py:154-173` |
| The library has no API Gateway, Cognito, authorizer, usage plan, SNS or SQS construct today | `src/cdk_auto_platform` (only `custom_lambda`, `events/lambda_source`, ECS, RDS, DynamoDB tables, GitHub OIDC) |
| `ServerlessBlueprint` (1.2.0) holds only `persistence_mode`; a tenant without a blueprint stays valid | `models/blueprints`, spec `serverless-infrastructure` |
| iden-q pins `cdk-auto-platform==1.1.0` and has the table components adopted; xtellaris does not pin it | `requirements.in` of each |

## Assumptions
1. The two reference architectures are the ones in the checkouts above: iden-q is the event driven one with the Lambda
   authorizer and xtellaris is the synchronous one with Cognito (the owner's description matches the code).
2. "Montar un soa sincrono con lambda autorizer y viceversa" means the same constructs, wired differently, with no copy.
3. The library keeps its rule that a consumer adopts in its own change after a release (`Out of scope` of the five open changes).
4. The library fails closed: an architecture with no declared authentication is a refusal, never a public API. xtellaris
   today does the opposite.
5. Runtime code (token minting, verification, the Lambda handlers) belongs to `ltzvf-cross-platform` or to the product,
   not to this library; only infrastructure is in scope.
6. No new repository and no cloud resource is needed.

## Open questions
| ID | Question | Readings | Recommended default |
| --- | --- | --- | --- |
| Q1 | Which axes must be interchangeable? | (a) only the authentication mechanism; (b) every construct (compute, API, messaging, persistence) independently; (c) b, plus a declarative blueprint that names the choice | **c** |
| Q2 | Is the target a catalogue of constructs (consumer writes the stack) or a stack builder (consumer declares a blueprint and the library builds)? | (a) catalogue only; (b) builder only; (c) catalogue first, builder on top | **c** |
| Q3 | "Certificados": what is the credential? API Gateway usage plans meter API keys only, a certificate does not map to a plan by itself | (a) mTLS on the custom domain as identity, plans only for keys; (b) mTLS plus an authorizer that maps the certificate subject to a usage key, so a certificate is metered; (c) client certificate as a signed JWT credential, not TLS | **b** (to be verified against the provider docs in stage 2) |
| Q4 | "Middlewares serverless": who are they? | (a) services of the estate calling each other (machine to machine); (b) external partners; (c) both | **c** |
| Q5 | Scope of the auth model: model all mechanisms, build only some? | (a) model: Cognito, Lambda authorizer, usage plan with key, mTLS, IAM SigV4, public; build the three the owner named plus public; (b) model and build all; (c) model only the three named | **a** |
| Q6 | What does the model deliver? | (a) a document; (b) a document and typed models in the library (like `models/blueprints`); | **b** |
| Q7 | How far does the `core_services` extraction go? | (a) only the generic parts (function per command or query, env injection, grant helpers, sweeps) and the Stripe, token MAC, mesh and web push grants stay in iden-q; (b) everything, product grants as plug-ins; (c) only the function factory | **a** |
| Q8 | Must adoption leave the deployed infrastructure unchanged (no logical id or name changes, zero diff against `main`), as `pin-infra-baseline` already requires for iden-q? | yes (zero diff); no (accept replacements where a name changes) | **yes** |
| Q9 | Sequence against the five open changes of the earlier discovery (P1 to P5) | (a) keep them as they are and build them first where this work needs them (deterministic references, observability); (b) fold them into this plan; (c) pause them | **a** |
| Q10 | The xtellaris gap (no authorizer when `user_pool_id` is absent): fix in xtellaris now, or only make the library refuse it? | (a) the library refuses and xtellaris fixes it when it adopts; (b) a separate fix in xtellaris first, in its own PR | **b** (it is a live exposure, not a design point) |
| Q11 | Ceiling for the non functional stage: nothing was said | use the skill premise (zero to about a million users, serverless, cost penalty accepted and bounded); or give numbers (users, requests per second, partners and keys) | **the premise** |
| Q12 | Where does the work live? | `cdk-auto-platform` (this folder) for the library and one adoption change in each product | **this folder** |

## Owner answers (Gate A, 2026-12-10)
Heard from the owner, in his words; the right column is how the analysis reads it from now on.

| Q | Answer | Reading used from here on |
| --- | --- | --- |
| Q1 | "todo lo reutilizable de iden-q y xtellaris" | Scope is every reusable infrastructure artifact of both products, not only authentication |
| Q2 | "todo y es importante aplicar la distribución de stacks que hace iden-q a toda la librería" | Catalogue of constructs and a builder on top; the iden-q split of one stack per concern becomes the layout of the whole library |
| Q3 | "solo usage plans con api keys" | Certificates (mTLS) are out of scope. C7 is dropped |
| Q4 | "ambos reusando la arquitectura soa asíncrona y por eventos"; corrected at Gate B: "los middlewares pueden ser por eventos o síncrono tipo api" | Middlewares are internal and external machine callers; each one may enter through the event driven architecture or through a synchronous API. Both are valid |
| Q5 | "Cognito, authorizer, usage plan" | Model and build these three. Public routes stay a per route declaration, not a mechanism (assumption) |
| Q6 | "ambos y seguir el concepto plug and play, packages, builds, lo que marca la librería con los blueprints" | A document plus typed models; components follow the library's models, modules, packages, build and blueprint layers |
| Q7 | "solo genérico" | Product specific helpers (Stripe, token MAC, mesh, web push) stay in iden-q |
| Q8 | "sí" | Adopting iden-q changes nothing that is deployed: zero diff, same logical ids |
| Q9 | "sí" (sent after the first round) | The five open changes stay as proposed and are built first where this work needs them |
| Q10 | "no, déjalo; xtellaris por ahora no lo tocamos. Sí traducimos a artefactos reutilizables, pero no tocamos nada y solo dejamos specs de lo que encontremos" | xtellaris is read only. Its artifacts become library components; no change, fix or adoption PR in xtellaris. What is found (the open API when `user_pool_id` is missing, for one) is written as library requirements and findings |
| Q11 | "la premisa, pero siempre documentando la limitación de serverless de precio/usuarios y poniendo esa información en el synth" | Zero to about a million users; each blueprint documents where serverless stops being the cheapest and `cdk synth` prints it |
| Q12 | "correcto, pero no tocamos xtellaris" | Work lives in `cdk-auto-platform`, plus one adoption change in iden-q; none in xtellaris |

Consequences: C7 (certificates) removed; C10 (xtellaris consumes the components) removed; a new capability **C12**,
`synth` reports the serverless price and user limits of the chosen blueprint (Q11); a new capability **C13**, the
library layout follows the iden-q stack split (Q2).

## Terms heard
| Heard as | Probably | Confirmed |
| --- | --- | --- |
| idenq | `iden-q` (`iden-q-tx-platform`) | no |
| tx-platform | `iden-q-tx-platform` | no |
| xtellaris | `xtellaris-platform` | no |
| cdk auto platform | `cdk-auto-platform` | no |
| soa | service oriented architecture, in the sense of the two CQRS reference architectures (synchronous, event driven) | no |
| lambda autorizer | Lambda authorizer (API Gateway REQUEST authorizer) | no |
| middlewares serverless | machine callers in front of serverless APIs (see Q4) | no |
| usage plans con api keys | API Gateway usage plans and API keys | no |
| certificados | client certificates, mTLS (see Q3) | no |
| modelizado del auth | a model (taxonomy) of the authentication mechanisms | no |
| core_services | the `CoreServices` construct in `tx_platform_stack/core_services/infrastructure.py` | no |

## Glossary
| Owner's term | Identifier | Definition |
| --- | --- | --- |
| arquitectura de referencia | `reference architecture` | A named, tested way to assemble a service: synchronous CQRS or event driven CQRS |
| componente | `component` | A construct of the library that does one job and has no product names |
| soa sincrono | `synchronous architecture` | Request and response behind an API, one function per command or query |
| soa por eventos | `event driven architecture` | Commands emit domain events consumed through queues |
| lambda autorizer | `lambda authorizer` | API Gateway authorizer that runs a function per request |
| cognito | `cognito` | Managed user pool authorizer |
| usage plan | `usage plan` | Per key throttle and quota in API Gateway |
| api key | `api key` | Credential metered by a usage plan |
| certificado | `client certificate` | Credential presented in mutual TLS |
| middleware serverless | `serverless middleware` | A machine caller of a serverless API (Q4) |
| modelizado del auth | `auth model` | The taxonomy of caller kinds and mechanisms |

## Gate B record (2026-12-10)
The owner approved Gate B. Two corrections and one decision came with the approval:
- **Q4:** middlewares may be event driven or a synchronous API. The earlier reading, event driven only, is withdrawn.
- **ECS:** the existing ECS stacks are out of this series; the layout convention applies to new serverless stacks only.
- Assumed numbers N1 to N6 of `02-nonfunctional.md` stand as written.
