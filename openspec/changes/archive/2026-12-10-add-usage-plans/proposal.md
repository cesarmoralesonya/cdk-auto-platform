## Why

A stage wide throttle is one bucket for every caller, so one noisy middleware starves the rest, and nothing meters a partner. The owner asked for usage plans with API keys as the authorization type for serverless middlewares.

Provenance: C6 (S5), Q3, Q4; finding X3. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `packages/usage_plans`: plan tiers (rate, burst, quota and period) attached to the stage in the same stack, and the key source (`HEADER` or `AUTHORIZER`).
- The package creates plans only. Keys are issued at runtime; no key resource and no key value is created by the template.
- `grant_manage_keys(grantee)`: create and update keys and attach them to the plans of this API only.
- A guard that every method of a metered group requires a key, except `OPTIONS`.
- A log format helper that records the key id for per caller usage.

## Capabilities

### New Capabilities
- `usage-plans`: usage plans and the narrow grant for managing API keys, so a caller authenticated by another mechanism is metered and limited per plan

### Modified Capabilities
None.

## Out of scope

- Issuing keys and onboarding partners: runtime code.
- Billing: the usage API lags and is approximate, bill from the consumer's own metering.
- Certificates and mutual TLS (Q3).
- Edge rate limits for unauthenticated traffic.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive. A plan attached to a stage must exist in the same stack as the stage, and a plan cannot follow a deleted stage; contained by building the plan from the REST API package. The key and plan limits (10,000 keys per account per Region, not adjustable) are documented.

## Depends on

`model-serverless-auth`, `add-rest-api-package`, and `add-lambda-authorizer` for key source `AUTHORIZER`.

Ready: yes
