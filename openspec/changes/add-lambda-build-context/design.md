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
