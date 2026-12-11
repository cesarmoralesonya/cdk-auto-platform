## 1. Tests first

- [ ] 1.1 Failing tests for the nine requirements; verify they fail for the right reason
- [ ] 1.2 Read the iden-q profile (`02-nonfunctional.md`) and pin its figures as a fixture; verify the binding limit is concurrency near 4,700 per second

## 2. Implementation

- [ ] 2.1 `ServerlessWorkload` and `raised_limits` validation in `models/limits` (depends: 1.1); verify the declaration scenarios pass
- [ ] 2.2 `evaluate_envelope` with cost lines by mechanism, binding limit and verdicts (depends: 2.1); verify the cost, binding and threshold scenarios pass
- [ ] 2.3 `report_serverless_envelope` with the warning, the refusal and the stale message naming the refresh task (depends: 2.2); verify the annotation and refusal scenarios pass
- [ ] 2.4 Builder accepts `workload` and leaves the app untouched on a refusal (depends: 2.3); verify the builder scenario passes
- [ ] 2.5 `docs/serverless-limits.md`: method, the refresh task dated 2027-05-25 with its owner (depends: 2.3); verify every figure cites a constant

## 3. Verify

- [ ] 3.1 `openspec validate report-serverless-envelope --strict --no-interactive` passes; verify the output is clean
- [ ] 3.2 Synthesise the fixture with and without the envelope and compare templates; verify they are equal
- [ ] 3.3 Corner case and security reports committed under `openspec/changes/report-serverless-envelope/`; verify both record PASS

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
