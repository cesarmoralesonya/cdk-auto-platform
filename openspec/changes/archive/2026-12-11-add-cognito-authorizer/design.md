## Context

xtellaris reads the pool id from CDK context and skips the authorizer when it is absent (`06-findings-xtellaris.md`, X1). iden-q does not use a pool. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. Raise on a missing pool

Rejected: Warn and continue: it makes a missing parameter a public API.

### 2. Accept the pool as a construct or as an id

Rejected: Only an id from context: a construct lets one stack create the pool and the API, and an id lets a pool owned elsewhere be used, as xtellaris does.

### 3. Cache TTL is a required parameter

Rejected: Default 300 seconds: a cached allow outlives a revocation by the TTL and that trade should be visible.

## Threat model

Assets: every route behind the pool. Elevation: an API deployed with no authorizer (the central threat, negative test). Spoofing: a token from another pool, covered by the authorizer being bound to one pool. Tampering and repudiation: runtime concerns. Denial: cost per active user (documented).

Checklist sections that apply: authentication, authorization, errors, cost and denial of service.

## Operations

Observable: authorizer 401 count through the API alarms. Rollback: revert the version; the logical id is kept. Post check: a request without a token is refused with 401 by the gateway.

## Migration plan

1. Land the pug and tests (one pull request).
2. Publish a minor version.
3. Not adopted in xtellaris by decision; available to any consumer.

## Risks and trade-offs

Moving a consumer from an optional to a required pool is a behaviour change for it. Mitigation: it is the consumer's choice to adopt, and the message says how.

## Open questions

None that change what is built.

## Log

- 1.1 and 2.1: the strategy also checks the route groups it receives, because the typed model alone lets a group name another pool, another mechanism or a usage plan. Each of those raises, so a token from a pool the group did not name never passes.
- 2.1: the identity source is required as well as the TTL, since it is the cache key. A spec with no protected group raises, because an authorizer nothing references fails at synth in the CDK anyway.
- 2.1: an id and a construct cannot be compared at synth, so a group that names an id while the pug binds a construct is accepted. Not fixable in infrastructure code.
- 3.3: the pug creates no IAM resource; the Cognito authorizer needs no invoke permission.
- Not done here: 4.1 and 4.2 belong to the owner (release workflow, merge and archive).

### Closure (housekeeping, 2026-12-11)

- Merge: PR 41, commit `dada615`.
- Release: shipped in `Version updated from 2.1.0 to 2.2.0` (commit `208d4fb`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder; none is invented here.
- This supersedes the earlier line saying 4.1 and 4.2 belong to the owner: the release ran and the archive is done here.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
