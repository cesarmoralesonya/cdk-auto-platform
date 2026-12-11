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

- Task 1.2 is not done: the iden-q repository is outside this session's scope, so `app.py` and the five stacks were not read. The order and tags come from D4 of `03-architecture-fit.md` and from `TagRulesBuilder`. D4 says "messaging then database"; the spec and this design only require persistence and messaging before compute, so the builder adds no edge between persistence and messaging. The proposal text "messaging and compute after persistence" is therefore not encoded for messaging. The owner should compare with iden-q at adoption.
- Only the API to compute prerequisite raises. Compute without persistence or messaging is allowed (the spec scenario "Two concerns" builds persistence and compute), and the edges are added only for requested concerns.
- A circular dependency is refused by CDK when `add_dependency` is called, earlier than synth as the threat model said. The test asserts that.
- A direct cross stack reference makes CDK emit an export by itself. The no export check therefore also has a test that proves the check sees one, and the base class refuses `export_value` and fails synth on an Output with an export name.
- The shared base class is `ServerlessConcernStack` in `stacks/serverless/concern_stack/component.py` so that it also satisfies the layout guard. The builder module `serverless_stacks.py` holds no stack class.
- The guard matches base class names ending in `Stack`; an alias without that suffix is not seen (said in `docs/stack-layout.md`).
- The builder also takes `stack_types`, so a product supplies its subclass; the design did not name it but the base classes create nothing, so the builder would otherwise be unusable.
- Task 3.2: no `cdk` CLI here. `App.synth()` of all five concerns gives five empty templates (no resources, no outputs), so the diff against the previous version is only the new stacks. The `cdk list` order was read from the cloud assembly instead.
- Task 3.3: no IAM grant is added, so there are no simulation commands.
- Tasks 4.1 and 4.2 are pending: the owner dispatches the release. `README.md` has no roadmap section on main, so there is nothing to tick there yet.
- The automated corner case and security gates were not run (plugin unavailable); the threat review was manual.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 27, commit `46ac2e8`.
- Release: shipped in `Version updated from 1.2.0 to 2.0.0` (commit `ed94b6a`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder; none is invented here.
- The Log said the corner case and security gates were not run. That is still true for this folder: no report exists for it.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
