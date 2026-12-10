## Why

iden-q authenticates every route with a request authorizer backed by a function. It deliberately has no identity sources and no cache because its web token is a cookie and its native token a header, and API Gateway requires every declared identity source to be present. The owner wants that mechanism available on the synchronous architecture too, with the same care about what is cached.

Provenance: C4 (S2, S3), Q5; iden-q gateway code. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `modules/lambda_authorizer`: a pug whose params take the function, the identity sources (an empty list is valid), the cache TTL and the fail mode, and which implements `RouteAuthorization`.
- Empty identity sources require a TTL of 0, because the identity sources form the cache key (verified).
- The invoke permission is scoped to the authorizer, not to each method.
- A fail mode `open` carries a reason and a bound, recorded in the authorizer description.
- The authorizer logical id is a parameter, so a product keeps the id of the authorizer it replaces.

## Capabilities

### New Capabilities
- `lambda-authorizer`: the request authorizer backed by a function as an authorization strategy with explicit cache, identity sources and fail mode

### Modified Capabilities
None.

## Out of scope

- The authorizer function code and token verification: `auth-custom-authorizer` skill and the consumer.
- Provisioned concurrency for the authorizer: a separate lever of the consumer.
- Revocation markers.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive. Contained by the id parameter, which matters because changing an authorizer `Type` forces a replacement and the logical id decides whether CloudFormation sequences it safely.

## Depends on

`model-serverless-auth`, `add-rest-api-package`.

Ready: yes
