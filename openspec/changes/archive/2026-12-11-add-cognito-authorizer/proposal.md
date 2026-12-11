## Why

One product attaches a user pool authorizer only when a context value is present and otherwise deploys every endpoint public, printing a warning. The owner wants the managed pool available on either architecture. The library mechanism must not have that failure mode.

Provenance: C4 (S2, S3), Q5, finding X1 and X2. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `modules/cognito_authorizer`: a pug whose params take a user pool (a construct or an id), the identity source and a cache TTL, and which implements `RouteAuthorization`.
- A missing or empty pool reference raises at synth with the argument and an example; there is no skip and no print.
- Any notice is a CDK annotation, never a print.
- The authorizer logical id is a parameter.

## Capabilities

### New Capabilities
- `cognito-authorizer`: the managed user pool authorizer as an authorization strategy that refuses to exist without a pool

### Modified Capabilities
None.

## Out of scope

- Creating the user pool, app clients, groups and MFA: a pool is a consumer decision and its price is the dominant line (`02-nonfunctional.md`).
- Role and tenant checks: runtime, the consumer's.
- Cognito token lifetime defaults (not verified).
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive. A consumer that relied on the open fallback would fail synth after moving to the pug; that is the point and it is not a break because no consumer uses the pug yet.

## Depends on

`model-serverless-auth`, `add-rest-api-package`.

Ready: yes
