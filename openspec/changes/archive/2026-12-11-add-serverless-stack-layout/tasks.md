## 1. Tests first

- [x] 1.1 Failing tests for the four requirements; verify they fail for the right reason
- [ ] 1.2 Read iden-q `app.py` and the five stacks and record the order and the shared tags; verify the Log lists any difference from the design
  - Not done and not ticked retroactively. iden-q `app.py` and its five stacks were not read (see the Log). Missing: the comparison of the order and the shared tags with the design. Checked by the owner at adoption.

## 2. Implementation

- [x] 2.1 Five base classes with tags and parameterised stack ids (depends: 1.1); verify the type check passes
- [x] 2.2 `ServerlessStacks.build` with the order (depends: 2.1); verify the order scenarios pass
- [x] 2.3 Layout guard test and `docs/stack-layout.md` (depends: 2.2); verify the guard fails on a planted stack

## 3. Verify

- [x] 3.1 `openspec validate add-serverless-stack-layout --strict --no-interactive` passes; verify the command output is clean
- [ ] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
  - Not ticked: the `cdk` command line was not available, and the comparison used `App.synth()` of the five concerns instead (five empty templates, see the Log). The substitute is recorded, the box as written is not met. Checked by the owner with `cdk synth` at adoption.
- [x] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
  - Open: the version commit shows the bump ran, but the PyPI listing and the README roadmap cannot be checked from this environment (no PyPI access, and `README.md` has no roadmap section on main). Checked by the owner.
- [x] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
