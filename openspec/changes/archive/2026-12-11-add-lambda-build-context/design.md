## Context

From the discovery in the marketplace repository (`docs/discovery/iac-capability`), validated at Gate A on 2026-12-09.

## Decisions

### 1. Derive from the Dockerfile

Rejected: A hand kept list per function. A list somebody must keep in step by hand is the failure this removes.

### 2. Return exclusions, not an include list

Rejected: Return the sources and let the caller invert. `LambdaPug.exclude` takes exclusions; no new parameter is needed.

### 3. Multi stage and `COPY --from` handled

Rejected: Treat every `COPY` alike. A `--from` source is another stage, not the context, so it must not be added to the context's needs.

## Threat model

Tampering: a malicious Dockerfile with a path that escapes the root; sources are resolved and refused when they leave the root. Denial: none. No secrets are read.

## Operations

Failure mode: a missing source raises at synth naming the file. Cost: fewer image pushes per deploy. Observability: the asset hash only changes when a source changes.

## Log

- 1.1: The hash fixture uses `aws_cdk.FileSystem.fingerprint`, the function CDK uses for the asset hash, so the test measures what a deploy would see.
- 2.1: Exclusions are listed from the files present at synth, so a file added later is excluded at the next synth, not before. Directories without a needed path are excluded whole, which keeps a large `node_modules` from being walked.
- 2.1: `ADD` of a URL, heredoc bodies and `COPY --from` sources are not context needs. A source with a variable cannot be resolved without a build, so it raises and points to an explicit `exclude`.
- 2.2: The escape check resolves symlinks, so a link that leaves the root is refused like a `..` path.
- 3.2: Pending. It needs a real multi image repository's Dockerfiles, which this change did not have access to.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 21, commit `211b8fb`.
- Release: shipped in `Version updated from 1.2.0 to 2.0.0` (commit `ed94b6a`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- Corner case and security reports exist under `corner-cases/` and `security/` (retroactive, PR 29, commit aba26b6); they state that they are not the official gate.
- Task 3.2 above says Pending; that line is stale. Task 3.2 was closed by PR 28 (commit 95760b0, `docs/measurements/lambda-build-context.md`), released in 2.1.0 (`d1d722c`, `Version updated from 2.0.1 to 2.1.0`): 53 Dockerfiles read, 52 exclusion sets produced, 1 error (a named source absent from a clean checkout), 0 named sources wrongly excluded.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
