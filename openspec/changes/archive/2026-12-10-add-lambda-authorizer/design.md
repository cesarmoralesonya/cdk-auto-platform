## Context

iden-q documents in its code why the identity list is empty and accepts that the function now runs on every request, including unauthenticated ones; that cost is $0.28 per million requests at 20 ms and 256 MB. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. Empty identity sources are allowed only with TTL 0

Rejected: Allowing a TTL with no sources: the cache key would be empty and one caller's decision could serve another's.

### 2. The invoke permission is scoped to the authorizer

Rejected: One permission per method: the permissions become the largest resource class of the stack, a problem iden-q already documents.

### 3. Fail mode is a declaration the construct records, the runtime behaviour is the function's

Rejected: Injecting the mode into the function environment: it couples the construct to a variable name the consumer owns.

## Threat model

Assets: the decision point in front of every route. Elevation: an authorizer that allows on its own error (fail mode declared and tested by the consumer; the construct refuses an undeclared mode). Spoofing: a cached allow reused across callers (identity sources and TTL rules). Denial: an authorizer cost and latency on every request (documented numbers). Fail open is allowed only with a reason and a bound.

Checklist sections that apply: authentication, authorization, errors, cost and denial of service.

## Operations

Observable: authorizer duration and errors through `add-lambda-observability`; 401 and 403 counts at the API. Rollback: revert the version and keep the logical id. Post check: a request without a token is refused and the function's invocation count rises by one.

## Migration plan

1. Land the pug and tests (one pull request).
2. Publish a minor version.
3. iden-q adopts it with a zero diff; the authorizer logical id stays.

## Risks and trade-offs

A cache TTL of 0 means one invocation per request. Mitigation: the cost is printed with the model docs and the TTL is the consumer's decision.

## Open questions

None that change what is built.

## Log

- `AWS::ApiGateway::Authorizer` has no Description property (aws-cdk-lib 2.278.0). The fail mode record is the resource `Metadata` key `FailMode`, also exposed as `pug.description`. The spec wording "authorizer description" is met by that record.
- CDK names the authorizer from the stack path and a hash. An adopter that wants a zero diff needs the old name, so the pug has an optional `name` beside `logical_id`.
- The CDK `RequestAuthorizer` already scopes its invoke permission to `.../authorizers/<id>`, so one permission exists whatever the method count. The test asserts count and shape, so a per method permission would fail it.
- The pug takes the `AuthSpec` and requires its custom-authorizer groups to carry the same decision as the pug parameters. Without that, the spec and the template could disagree on TTL or fail mode. Cognito and metered groups are refused here; they belong to their own changes.
- The IAM checks and a real deploy were not run (no AWS account in this session).
