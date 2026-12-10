## 1. Tests first

- [ ] 1.1 Failing tests for the five requirements including the six cell matrix; verify they fail for the right reason

## 2. Implementation

- [ ] 2.1 `ServerlessArchitecture` and the optional blueprint field (depends: 1.1); verify the existing tenant scenario passes
- [ ] 2.2 `ServerlessPlatformBuilder` (depends: 2.1); verify the matrix and messaging scenarios pass
- [ ] 2.3 Docs: the matrix, the six cells with their cost line and an example for each style (depends: 2.2); verify every example synthesises

## 3. Verify

- [ ] 3.1 `openspec validate add-serverless-composition --strict --no-interactive` passes; verify the command output is clean
- [ ] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [ ] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
