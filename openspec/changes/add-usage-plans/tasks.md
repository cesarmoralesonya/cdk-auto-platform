## 1. Tests first

- [x] 1.1 Failing tests for the five requirements; verify they fail for the right reason
- [x] 1.2 List the not verified items of `auth-usage-plans` as the verification debt of the first adopter; verify the list is in the design Log

## 2. Implementation

- [ ] 2.1 Plans and stage attachment (depends: 1.1); verify the plan scenarios pass
- [ ] 2.2 Key source and the guard for metered methods (depends: 2.1); verify the method scenarios pass
- [ ] 2.3 `grant_manage_keys` (depends: 2.1); verify the grant scenarios pass
- [ ] 2.4 Log format helper and docs with the limits and the 403, 429 and 401 differences (depends: 2.2); verify each limit cites its source

## 3. Verify

- [ ] 3.1 `openspec validate add-usage-plans --strict --no-interactive` passes; verify the command output is clean
- [ ] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [ ] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
