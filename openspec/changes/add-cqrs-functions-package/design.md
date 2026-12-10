## Context

The two copies are believed to share a shape (a function per feature, environment, grants); only iden-q's was read in full. The first task compares them. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. Product behaviour attaches through a per function hook

Rejected: A plug in class per product feature: it recreates iden-q's 35 helpers inside the library under another name.

### 2. The package grants nothing by default beyond its own logs and declared tables

Rejected: A broad default role: least privilege is verified against IAM and a grant widened to make something work is a decision, not a default.

### 3. `LambdaPug` builds every function

Rejected: A second lambda builder: the pug already defaults tracing to ACTIVE and carries the image build.

### 4. A spike precedes the generalisation

Rejected: Designing the hook from one product: it would fit iden-q and not xtellaris.

## Threat model

Assets: the permissions of every function. Elevation: a default grant wider than needed (asserted by a test over the synthesised role), a hook that attaches a grant to the wrong function (the hook receives one function). Information disclosure: environment values; secrets are read at runtime by name, never placed in the environment. Denial: unbounded concurrency (parameter).

Checklist sections that apply: authorization, secrets, infrastructure, cost and denial of service.

## Operations

Observable: per function alarms through `add-lambda-observability`. Rollback: revert the version and keep the ids. Post check: iden-q's `scripts/infra_diff.py` against `main` shows zero differences after adoption.

## Migration plan

1. Spike and the package for commands and queries (one pull request each).
2. Publish a minor version.
3. iden-q adopts it one feature group at a time, each a pull request with a zero diff and the pinned inventory test.

## Risks and trade-offs

The hook is more indirection than the product's direct code. Mitigation: only the generic part moves, and the product's helpers stay as plain functions it passes in.

## Open questions

None that change what is built.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
