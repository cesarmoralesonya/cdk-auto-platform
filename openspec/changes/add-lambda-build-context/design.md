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

Empty until the work starts; each task writes what it taught that this design did not say.
