## Context

`auth-usage-plans` gives the design and a tested reference; its list of what was not verified (a deployment, the 403, 429 and quota behaviour, the authorizer returning the key, how long a disabled key keeps passing) is carried into this change as the not verified list. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. Plans are infrastructure, keys are data

Rejected: Keys in the template: the value would live in the template and in version control.

### 2. Key source `AUTHORIZER` is the documented preference

Rejected: Only `HEADER`: the partner would hold a key whose leak is a theft of quota; with the authorizer a stolen token is the one thing to revoke.

### 3. The grant is limited to this API's plans

Rejected: A wildcard on API keys: it would let a runtime role attach a key to any plan of the account.

### 4. Plans are attached to the stage by the package

Rejected: Letting the consumer attach: a plan not attached to a stage limits nothing and the guard could not tell.

## Threat model

Assets: the quota of every caller and the keys. Elevation: a runtime role that attaches keys anywhere (grant with a denied action, simulated against the real role). Spoofing: a key presented as an identity (the plan never authenticates, rule A4). Information disclosure: a key value in the template (guard). Denial: the key limit, an unmetered method (guard). Repudiation: the key id in the access log.

Checklist sections that apply: authentication, authorization, secrets, infrastructure, cost and denial of service.

## Operations

Observable: 429 per plan alarm and a dashboard of top callers. Rollback: detach the plan, which removes the limit but not the access; documented. Post check: a keyed request passes, a keyless one is refused with 403, the over limit one with 429, and the first adopter in dev lists which of those it could not exercise.

## Migration plan

1. Land the package, the grant and the guards (one pull request).
2. Publish a minor version.
3. The first middleware that adopts it closes the not verified list in dev.

## Risks and trade-offs

Plan limits on `{proxy+}` apply to every sub path; an expensive endpoint needs its own resource or an in function limit. Throttling is best effort and a burst may slightly exceed the number.

## Open questions

None that change what is built.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
