## Context

The first numbers are those of `02-nonfunctional.md`: $5.98 per million authenticated requests, Cognito Essentials $14,850 per month at one million active users, crossover near 12 million requests per month. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. Constants in the library with a read date, refreshed by a release

Rejected: Looking prices up at synth: it makes synth depend on the network and on a price API whose output changes under the consumer's feet, breaking reproducible builds.

### 2. Information annotation when fresh, warning when stale

Rejected: Raising when stale: it would stop a deploy for a document problem; a warning is visible, acknowledgeable and fail closed under `--strict`.

### 3. The reference workload is a parameter with the document's values as the stated defaults of the report only

Rejected: Hiding the assumptions: the report prints them next to every figure so nobody reads an assumption as a measurement.

## Threat model

Assets: the accuracy of what is told to the owner and the auditor. Entry points: none at runtime. Abuse cases: a stale price presented as current (warning), an assumption presented as a fact (printed with it), a constant without a source (test fails). No secret and no personal data.

Checklist sections that apply: cost and denial of service, privacy.

## Operations

Observable: the annotation in `cdk synth` output and in the CDK tree. Rollback: stop calling the helper. Post check: synth of the fixture prints one information line per blueprint.

## Migration plan

1. Land constants, helper and docs (one pull request).
2. Publish a minor version.
3. The composition change calls it; adopters see the report at their next synth.

## Risks and trade-offs

The constants need a maintainer: a release is needed to refresh them. Mitigation: the 180 day warning names the file and the page to re-read.

## Open questions

None that change what is built.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
