## 1. Tests first

- [x] 1.1 Failing tests for the six requirements, one per scenario; verify they fail for the right reason before any code exists
- [x] 1.2 A guard test that the package carries no product string; verify it fails when a product name is planted

## 2. Implementation

- [x] 2.1 Enums and dataclasses in `models/auth` (depends: 1.1); verify the type check passes
- [x] 2.2 Validation of rules A1 to A9 with messages that name the rule (depends: 2.1); verify the scenarios pass
- [x] 2.3 `all_valid_combinations()` helper (depends: 2.2); verify it yields every valid pair of authenticator and meter
- [x] 2.4 `docs/auth-model.md` derived from `04-auth-fit.md` (depends: 2.2); verify every rule id appears once

## 3. Verify

- [x] 3.1 `openspec validate model-serverless-auth --strict --no-interactive` passes; verify the command output is clean
- [x] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [x] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
  - Open: the version commit shows the bump ran, but the PyPI listing and the README roadmap cannot be checked from this environment (no PyPI access, and `README.md` has no roadmap section on main). Checked by the owner.
- [x] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
