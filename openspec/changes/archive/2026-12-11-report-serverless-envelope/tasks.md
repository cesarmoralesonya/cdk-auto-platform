## 1. Tests first

- [x] 1.1 Failing tests for the nine requirements; verify they fail for the right reason
- [x] 1.2 Read the iden-q profile (`02-nonfunctional.md`) and pin its figures as a fixture; verify the binding limit is concurrency near 4,700 per second

## 2. Implementation

- [x] 2.1 `ServerlessWorkload` and `raised_limits` validation in `models/limits` (depends: 1.1); verify the declaration scenarios pass
- [x] 2.2 `evaluate_envelope` with cost lines by mechanism, binding limit and verdicts (depends: 2.1); verify the cost, binding and threshold scenarios pass
- [x] 2.3 `report_serverless_envelope` with the warning, the refusal and the stale message naming the refresh task (depends: 2.2); verify the annotation and refusal scenarios pass
- [x] 2.4 Builder accepts `workload` and leaves the app untouched on a refusal (depends: 2.3); verify the builder scenario passes
- [x] 2.5 `docs/serverless-limits.md`: method, the refresh task dated 2027-05-25 with its owner (depends: 2.3); verify every figure cites a constant

## 3. Verify

- [x] 3.1 `openspec validate report-serverless-envelope --strict --no-interactive` passes; verify the output is clean
- [x] 3.2 Synthesise the fixture with and without the envelope and compare templates; verify they are equal
- [x] 3.3 Corner case and security reports committed under `openspec/changes/report-serverless-envelope/`; verify both record PASS

## 4. Release

- [x] 4.1 Minor release by the workflow; verify the version appears on PyPI (the README has no roadmap section, so there is nothing to tick there)
- [x] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
