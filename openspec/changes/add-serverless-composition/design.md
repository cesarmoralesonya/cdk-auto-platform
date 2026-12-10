## Context

Style and authentication are independent inputs (D1). The builder is the second layer on top of the catalogue (D3). Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. `architecture` is an optional field of the blueprint, required by the builder

Rejected: A required field on the blueprint: it would break every 1.2.0 consumer; an optional one is additive and the builder still refuses a missing declaration.

### 2. Messaging exists only for `event_driven`

Rejected: Always creating the messaging stack: a synchronous consumer would pay for and own resources it does not use.

### 3. The six cells are one parametrised test

Rejected: Six handwritten tests: they drift, and adding a mechanism would need a new test per style.

## Threat model

Assets: the whole platform's authentication posture. Elevation: a combination that leaves a route open (the matrix test runs the auth aspect on every cell). Denial: the cost report is called, so a choice is visible. A combination the model refuses fails before any resource is built.

Checklist sections that apply: authentication, authorization, infrastructure, cost and denial of service.

## Operations

Observable: the limits report at synth and the API alarms. Rollback: stop passing `architecture`. Post check: the matrix test and the existing-tenant test pass.

## Migration plan

1. Land the declaration, the builder and the matrix (one pull request).
2. Publish a minor version.
3. iden-q adopts the builder in its own change; its first cell is event driven with the request authorizer.

## Risks and trade-offs

The builder is a convenience over the catalogue and can lag it. Mitigation: it only composes public packages, so anything it can do a consumer can write by hand.

## Open questions

None that change what is built.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
