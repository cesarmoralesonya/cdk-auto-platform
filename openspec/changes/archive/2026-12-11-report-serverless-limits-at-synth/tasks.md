## 1. Tests first

- [x] 1.1 Failing tests for the four requirements; verify they fail for the right reason
- [x] 1.2 Re-read the prices and limits of `02-nonfunctional.md` against the provider pages and record the date; verify each constant has its URL

## 2. Implementation

- [x] 2.1 Constants module with units, sources and dates (depends: 1.2); verify the completeness test passes
- [x] 2.2 `report_serverless_limits` and the staleness rule (depends: 2.1); verify the annotation scenarios pass
- [x] 2.3 `docs/serverless-limits.md` (depends: 2.2); verify every figure cites a constant

## 3. Verify

- [x] 3.1 `openspec validate report-serverless-limits-at-synth --strict --no-interactive` passes; verify the command output is clean
- [x] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [x] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
  - Open: the version commit shows the bump ran, but the PyPI listing and the README roadmap cannot be checked from this environment (no PyPI access, and `README.md` has no roadmap section on main). Checked by the owner.
- [x] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
