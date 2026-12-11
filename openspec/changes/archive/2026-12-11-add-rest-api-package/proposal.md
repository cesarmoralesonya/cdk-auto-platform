## Why

Both products wrote the same API Gateway construct: a REST API with a stage, command and query routes per feature, public feature lists, CORS on gateway errors and throttles. One of them attaches the authorizer only if a context value is present. A shared package with the authorization as a required strategy removes the copy and the open deployment.

Provenance: C1, C2, C3 (S1, S2), X3, X5, X6; decision D2. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `packages/rest_api`: `RestApiPackage` with stage name, stage throttle (rate and burst, required), per route throttle overrides and gateway responses that carry CORS headers.
- Per feature enrolment of command and query functions as proxy routes; the public feature lists are parameters, and any feature not listed is protected.
- An authorization strategy protocol (`RouteAuthorization`) the package calls for every method; building without one raises.
- An aspect that fails synth for a method with no authorization that is not in the public list.
- Optional 5xx and 429 alarms with an optional notification topic.
- The construct id and the logical ids of the API, stage and authorizer are parameters so an adopter keeps them.

## Capabilities

### New Capabilities
- `rest-api`: a REST API package with required throttles, CORS on gateway errors, per feature proxy routes, an explicit public route list and a pluggable authorization strategy that it refuses to build without

### Modified Capabilities
None.

## Out of scope

- Any mechanism: Cognito, the request authorizer and usage plans are their own changes.
- HTTP API (decision D7).
- Route lists and throttle numbers: the product's.
- Permission collapse (a resource policy size optimisation): task 1.1 reads it and records in the Log whether it is generic before it is decided.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive and opt in. The package changes nothing for existing consumers. Risk on adoption is a changed logical id; contained by the id parameters and the zero diff gate (Q8).

## Depends on

`model-serverless-auth` (the strategy takes an `AuthSpec`), `add-serverless-stack-layout` (the API stack).

Ready: yes
