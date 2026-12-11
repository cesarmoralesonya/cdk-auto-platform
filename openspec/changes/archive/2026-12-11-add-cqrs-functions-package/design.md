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

Each task writes what it taught that this design did not say.

- Task 1.1 is not done. It needs xtellaris `core_services`, which is read only by decision of the owner and was not opened in this work. The package is shaped from iden-q alone (commit e4ea3e8 of `iden-q-tx-platform`, read only). Before a second product adopts it, compare that copy and record the differences here.
- iden-q's generic part, as read: a site per (domain, feature), a command function and a query function per site named `<domain>-<feature>-commands|queries`, a base environment, table read or read write grant by kind, log retention, and about 35 product grants called inline. The code path, the memory, the timeout, the environment contributors and the exclusions are all product values, so they are parameters here with no defaults.
- Task 1.2 is not ticked. Its check is that three real iden-q helpers synthesise to the same statements through the hook. iden-q's helpers import `ltzvf_cross_platform` and product modules that are not installable here, so they were not run. What exists is a test with neutral replicas of the three shapes (a secret read, a stream put, a parameter read, statement shapes read from iden-q) attached through the hook and directly, with equal synthesised statements. Run the real helpers on the iden-q side before adoption; the zero diff on iden-q stays the gate.
- The functions are built directly under the caller's scope and not inside an intermediate construct. An intermediate construct would change every construct path and so every logical id of the role and policy, which `logical_ids` (function only) could not repair.
- The spec said the default role holds only logs and table reads. LambdaPug turns tracing on by default, which adds the two X-Ray write actions. The requirement now names them; `tracing=DISABLED` removes them.
- CDK's `grant_read_data` adds `GetRecords` and `GetShardIterator` on the table ARN. They have no effect on a table (they apply to stream ARNs), and keeping the CDK grant keeps adoption a zero diff. A narrower statement would be a diff on every adopter.
- Log retention is not attached by the package: iden-q skips it on LOCAL for a product reason, so it stays in the hook.
- Not fixed, documented: environment variable names reserved by Lambda and the 4 KB environment limit are checked by CloudFormation at deploy, not at synth.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 40, commit `ae56b33`.
- Release: shipped in `Version updated from 2.0.1 to 2.1.0` (commit `d1d722c`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder; none is invented here.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
