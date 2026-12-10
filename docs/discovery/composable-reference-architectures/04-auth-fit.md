# Authentication fit: the auth model

Source: `01-functional.md`, `02-nonfunctional.md`, `03-architecture-fit.md`. Date: 2026-12-10. Reasoned with the `auth-fit`
skill; the mechanism identifiers are the ones it defines. This file is the **model of the authentication that can exist**
(S6), and the document half of Q6; the typed half is the change `model-serverless-auth`.

## The model

Three nouns. A **caller kind** says who calls. A **mechanism** says how the caller is authenticated or metered. A
**route group** says which routes a pair of them protects.

| Mechanism | Role | Built by | Offered by the library |
| --- | --- | --- | --- |
| `cognito` | authenticates people | `add-cognito-authorizer` | yes |
| `custom-authorizer` | authenticates people or machines with a token or a rule you write | `add-lambda-authorizer` | yes |
| `usage-plan` | meters and limits a caller that something else authenticated, with API keys | `add-usage-plans` | yes |
| `public` | no authentication, by decision | a route list on the API, not a construct | yes, as a declaration |
| IAM (SigV4), mTLS | other ways to authenticate | none | **no** (Q3, Q5: out of scope, named so nobody expects them) |

### Rules of composition (what the typed model enforces at synth)

| ID | Rule | Reason |
| --- | --- | --- |
| A1 | A route group has exactly one **authenticator**: `cognito`, `custom-authorizer` or `public`. API Gateway attaches one authorizer to a method | no method is left without a decision |
| A2 | An API with no declared authentication, or a route that no group covers, **raises at synth** and names the route | xtellaris deploys open today |
| A3 | `cognito` raises without a user pool reference (an id or a construct); it never skips itself | same |
| A4 | `usage-plan` is a **meter** on top of an authenticator, never alone, unless the group is `public` and the plan is declared as protection against abuse | "an API key is not authentication" (`auth-fit`) |
| A5 | `usage-plan` has a key source: `HEADER` (the client sends the key) or `AUTHORIZER` (the authorizer returns the key). `AUTHORIZER` requires `custom-authorizer` on that group | a stolen token is then the only thing to revoke |
| A6 | `custom-authorizer` takes its cache TTL, identity sources and **fail mode** (`closed` or `open` with a reason and a bound) as parameters with no default | the fail open of iden-q must be written, never inherited |
| A7 | Two authentication planes may coexist on one API only on different route groups (people through `cognito`, machines through `custom-authorizer`) | "a partner who also has end users: two planes, not one" |
| A8 | A key value is never an input of any construct | it would live in the template and in version control |
| A9 | The `OPTIONS` preflight is the only method allowed to be keyless inside a metered group, and the allowance is a named constant | CORS preflight carries no credentials |

### Caller kinds and their mechanisms

| Caller | Where from | Mechanism | Cost at the ceiling (2026-12-10) | Revocation | Fail mode |
| --- | --- | --- | --- | --- | --- |
| End user, browser and native app | browser, phone | `cognito` or `custom-authorizer`: **the consumer's choice, both offered** (xtellaris uses the first, iden-q the second) | Cognito Essentials about $14,850 per month at 1,000,000 monthly active users; authorizer about $28 per month at 100 million requests, plus the sign in code you own | Cognito: until the token expires; authorizer: your marker, extended by the cache TTL | closed |
| Service of the estate (internal middleware) | another stack of ours | `custom-authorizer + usage-plan` with key source `AUTHORIZER` | $0.28 per million requests for the authorizer; the plan carries no charge found | Revoke the credential; the cache TTL bounds the delay | closed |
| External partner middleware | a partner's server | `custom-authorizer + usage-plan`, key source `AUTHORIZER` (preferred: the partner never holds a key) or `HEADER` | same | Disable the key, measure the delay before promising a time to the partner (not measured) | closed |
| Anyone, public routes | internet | `public`, listed route by route, with a throttle and the cost line | $3.50 per million requests plus the function, at the account limits | n/a | n/a |

Middlewares (Q4) may enter through either architecture. Synchronous API: the route authenticates, meters and answers.
Event driven: the route authenticates, meters, accepts and emits an event, so a partner's burst is absorbed by a queue
and not by synchronous compute. The mechanism is the same in both, which is the point of the interchangeability matrix.

### Usage plan facts the construct depends on (verified 2026-12-10)

- 300 plans per Region, 10 plans per key, **10,000 keys per account per Region, not adjustable** ([API Gateway quotas](https://docs.aws.amazon.com/general/latest/gr/apigateway.html)). Past 10,000 keys a second account or another mechanism is needed.
- Authorizer result cache: default 300 s, maximum 3,600 s, **cannot be raised**; identity sources are the cache key; caching needs a policy covering every method ([Lambda authorizers](https://docs.aws.amazon.com/apigateway/latest/developerguide/configure-api-gateway-lambda-authorization-with-console.html)). With `AUTHORIZER` as key source, a cached decision also caches the key.
- **Not verified**: how long a disabled key keeps passing, the 403 and 429 behaviour on a live API, and the authorizer returning the key. They are the "not verified" list of the usage plan change, to be closed by the first adopter in dev.

## Abuse cases the model must refuse (input to `secure-design-checklist`)

| Abuse | Refused by |
| --- | --- |
| Deploying with the identity parameter missing, leaving the API open (found in xtellaris) | A2 and A3, with a negative test per mechanism |
| A key value committed in a template | A8 and a guard on the synthesised template |
| A route added later with no authorization | The auth aspect fails synth for any method not covered by a route group |
| A metered group where a method does not require a key | A guard on the template, as in `auth-usage-plans` |
| A cached allow after revocation | A6 forces the TTL to be a visible parameter; documented bound |
| A tenant id taken from the body | Not infrastructure: consumer runtime code (`auth-implementation`); the library only passes claims through the authorizer context |
| A machine credential used from an unexpected place | Not infrastructure; consumer runtime |

## What each mechanism leaves to the consumer

Token minting, signing keys (see `add-split-key-construct`), the claims contract, the revocation marker, onboarding of
keys (created at runtime with a narrow grant, the library supplies the grant), and the audit trail. The library
supplies the infrastructure and the guards, never a secret and never a default.
