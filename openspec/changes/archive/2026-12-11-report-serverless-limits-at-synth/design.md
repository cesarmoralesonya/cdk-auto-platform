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

- 2026-12-10, task 1.2: prices and limits re-read against the provider pages. Confirmed: API Gateway $3.50 per million (first 333 million), Lambda $0.20 per million and $0.0000166667 per GB second, DynamoDB $0.125 and $0.625 per million, Cognito Essentials $0.015 and Plus $0.020 per user with a 10,000 free allowance, SQS payload and 64 KB billing chunk, API Gateway quotas (10,000 API keys not adjustable, 300 usage plans, 10 plans per key, 10 MB payload, burst 5,000 with 1,250 in some newer Regions), Lambda 1,000 concurrency. The integration timeout of 29,000 ms is now listed as adjustable for Regional and private APIs, which the discovery said was fixed; the constant records it.
- Not re-read, carried from `02-nonfunctional.md` with a `note` on the constant: the SQS price, the authorizer cache maximum and the DynamoDB partition limits (the pages are JavaScript shells or did not show the value), and the Fargate rates (from AWS blogs, not in the pricing page text).
- The 12 million crossover is 12.0 from $72.08 / $5.98 per million, so the report prints it rounded to a whole million.
- A report on a stale fixture emits one warning per stale constant, so a fully stale module warns about every constant. The release that refreshes the constants clears them together.
- No new resource and no IAM grant: the template equality test covers task 3.2, and task 3.3 has nothing to simulate.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 22, commit `53b44ac`.
- Release: shipped in `Version updated from 1.2.0 to 2.0.0` (commit `ed94b6a`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- Corner case and security reports exist under `corner-cases/` and `security/` (retroactive, PR 29, commit aba26b6); they state that they are not the official gate.
- Not verified, carried from the Log above: the SQS price, the authorizer cache maximum, the DynamoDB partition limits and the Fargate rates are recorded with a `note` on their constants and were not re-read. 2.0.1 (`80d2a6b`, PR 36) states the carried over figures in the docs.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
