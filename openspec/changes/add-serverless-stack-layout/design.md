## Context

iden-q `app.py` creates the stacks in a fixed order and adds dependencies with `add_dependency`; the library documents the same rule in `docs/stack-pattern.md`. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. One stack per concern with the order encoded in the builder

Rejected: One stack for everything, the retired iden-q shape: one failed resource blocks the whole update and diffs are unreadable.

### 2. References by deterministic name, no exports

Rejected: CloudFormation exports: an export blocks changing or deleting the exporting resource while it is imported (`docs/stack-pattern.md`).

### 3. The stack id is a parameter

Rejected: Fixed ids `serverless-<concern>`: adopting would rename every stack, which CloudFormation treats as a new stack.

### 4. A guard test over the repository tree for the layout

Rejected: A convention in a document: this repository's rule is that a rule broken one file at a time becomes a test.

## Threat model

Assets: availability of independently deployable stacks. Entry points: none at runtime. Abuse cases: a stack that exports and so blocks a delete (guard on the template), a circular dependency (raised at synth by CDK, tested). Infrastructure blast radius: the base stacks create nothing by themselves.

Checklist sections that apply: infrastructure.

## Operations

Observable: the dependency order printed by `cdk list`. Rollback: stop using the builder. Post check: synth of a fixture with all five concerns lists them in order.

## Migration plan

1. Land base classes, builder and guard (one pull request).
2. Publish a minor version.
3. iden-q adopts it in its own change with a zero diff against `main`.

## Risks and trade-offs

Five base classes may feel like ceremony for a consumer with two concerns. Mitigation: concerns are requested individually; an unused one is not created.

## Open questions

None that change what is built.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
