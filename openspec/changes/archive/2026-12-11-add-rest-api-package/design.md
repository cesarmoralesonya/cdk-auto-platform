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

- 1.1 (not fully verified): the products' gateway code and the permission collapse could not be read in this session
  (iden-q is outside the repository scope; xtellaris is read only by decision of the owner). What is in, taken from
  `03-architecture-fit.md` and `06-findings-xtellaris.md` only: stage and per route throttles (in), gateway responses
  with CORS (in), per feature command and query proxy enrolment with public lists as parameters (in), the request
  authorizer and the Cognito authorizer (out, own changes), route lists and throttle numbers (out, the product's),
  permission collapse (out: nothing read says it is generic, so it is not built; revisit when someone reads the code).
- A REST API publishes no 429 metric; throttles count inside `4XXError`. The alarm named for 429 is the 4xx alarm.
- CDK creates the account wide API Gateway log role (`AWS::ApiGateway::Account`) by default. The package turns it off
  so adopting it never changes an account setting.
- A stage logical id override and an authorizer logical id override are applied with `override_logical_id`; the
  deployment keeps its content hash id.
- Commands are POST and queries are GET on `/<feature>/{commands,queries}/{proxy+}`. That layout is this package's
  choice; an adopter whose paths differ needs a parameter, which is not added until one asks.
- Stricter than the spec: a route that is public in the `AuthSpec` but in no public list raises instead of being
  protected, so the list and the spec cannot disagree.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 39, commit `85c4602`.
- Release: shipped in `Version updated from 2.0.1 to 2.1.0` (commit `d1d722c`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder; none is invented here.
- The permission collapse that the Log left out was later built as an opt in setting by `collapse-rest-api-invoke-permissions` (PR 49, released in 2.4.0).
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
