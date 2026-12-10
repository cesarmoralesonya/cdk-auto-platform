## Context

iden-q `api_gateway` is 858 lines and xtellaris `api_gateway` 374; the same enrolment shape appears twice. xtellaris explains in a comment that authorizer 401 and throttle 429 responses need CORS headers or the browser shows a network error. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. Authorization is a required strategy object

Rejected: A boolean per mechanism or an optional authorizer: an optional authorizer is how an API ships open.

### 2. Throttles are required parameters with no default

Rejected: A library default: iden-q uses 5,000 per second at the stage and 20 per second on sensitive routes, xtellaris 1,000; a default would be one of them silently.

### 3. Public routes are an explicit list; an unlisted feature is protected

Rejected: A list of protected routes: forgetting one would leave it open.

### 4. Logical ids come from parameters

Rejected: Library chosen ids: adoption would replace the API and change its URL.

## Threat model

Assets: every route behind the gateway, the stage throttle. Entry points: every route. Trust boundary: the internet and the gateway. Abuse cases: a route with no authorization (aspect fails synth), a throttle forgotten (required argument), a public list that grows by accident (explicit list reviewed in the diff), an error response without CORS (test). Denial: a missing stage throttle exposes concurrency, so the throttle is required.

Checklist sections that apply: authentication, authorization, input handling, infrastructure, cost and denial of service.

## Operations

Observable: 5xx and 429 alarms, access logs with the key id when usage plans are used. Rollback: revert the version and keep the logical ids. Post check: the deployed OpenAPI document lists the routes, and an unauthenticated call to a protected route is refused (a 403 proves nothing about the route existing, see the product's own rule).

## Migration plan

1. Land the package with a fixture API (one pull request).
2. Publish a minor version.
3. iden-q adopts it in its own change with a zero diff; each adoption is its own pull request.

## Risks and trade-offs

A package that serves two products' needs risks being the union of both. Mitigation: only what both write is in; everything else is a parameter or stays in the product.

## Open questions

None that change what is built.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
