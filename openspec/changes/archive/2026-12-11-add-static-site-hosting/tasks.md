## 1. Tests first

- [ ] 1.1 Read xtellaris `web_ingress` in full and record what is generic in the Log; verify each item is marked in or out
  - Not done and not ticked retroactively. xtellaris `web_ingress` (174 lines) was not read, because xtellaris is read only by decision of the owner. Missing: the reading and the in or out list from the source. Checked by the owner, or a session with read access.
- [x] 1.2 Failing tests for the four requirements (depends: 1.1); verify they fail for the right reason

## 2. Implementation

- [x] 2.1 Bucket, distribution and record (depends: 1.2); verify the scenarios pass
- [x] 2.2 Docs with the cost drivers cited (depends: 2.1); verify each figure cites its source

## 3. Verify

- [x] 3.1 `openspec validate add-static-site-hosting --strict --no-interactive` passes; verify the command output is clean
- [x] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [x] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
  - Open: the version commit shows the bump ran, but the PyPI listing and the README roadmap cannot be checked from this environment (no PyPI access, and `README.md` has no roadmap section on main). Checked by the owner.
- [x] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
