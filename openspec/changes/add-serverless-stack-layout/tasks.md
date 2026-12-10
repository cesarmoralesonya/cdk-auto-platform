## 1. Tests first

- [ ] 1.1 Failing tests for the four requirements; verify they fail for the right reason
- [ ] 1.2 Read iden-q `app.py` and the five stacks and record the order and the shared tags; verify the Log lists any difference from the design

## 2. Implementation

- [ ] 2.1 Five base classes with tags and parameterised stack ids (depends: 1.1); verify the type check passes
- [ ] 2.2 `ServerlessStacks.build` with the order (depends: 2.1); verify the order scenarios pass
- [ ] 2.3 Layout guard test and `docs/stack-layout.md` (depends: 2.2); verify the guard fails on a planted stack

## 3. Verify

- [ ] 3.1 `openspec validate add-serverless-stack-layout --strict --no-interactive` passes; verify the command output is clean
- [ ] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [ ] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
