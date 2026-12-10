## 1. Spike

- [ ] 1.1 Compare iden-q and xtellaris `core_services` line by line and record the common shape and the differences in the Log; verify the Log lists every difference
- [ ] 1.2 Express three real iden-q helpers (a secret read, a table read, a stream put) through the hook on a copy; verify they synthesise to the same policy statements

## 2. Tests first

- [x] 2.1 Failing tests for the five requirements (depends: 1.2); verify they fail for the right reason

## 3. Implementation

- [x] 3.1 `FeatureSite` and `CqrsFunctions` for commands and queries (depends: 2.1); verify the function scenarios pass
- [x] 3.2 Hook, declared table access and the minimal role (depends: 3.1); verify the hook and role scenarios pass
- [x] 3.3 Docs with the hook contract and an example that is not a product (depends: 3.2); verify the example synthesises

## 4. Verify

- [x] 4.1 `openspec validate add-cqrs-functions-package --strict --no-interactive` passes; verify the command output is clean
- [ ] 4.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [x] 4.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 5. Release

- [ ] 5.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 5.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
