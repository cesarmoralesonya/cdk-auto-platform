## 1. Tests first

- [ ] 1.1 Failing tests for the four requirements; verify they fail for the right reason

## 2. Implementation

- [ ] 2.1 Pug with validation (depends: 1.1); verify the cache scenarios pass
- [ ] 2.2 Scoped permission and the fail mode description (depends: 2.1); verify the permission and fail mode scenarios pass
- [ ] 2.3 Docs with the latency and cost of cache 0 and the 3,600 second ceiling (depends: 2.2); verify each figure cites its source

## 3. Verify

- [ ] 3.1 `openspec validate add-lambda-authorizer --strict --no-interactive` passes; verify the command output is clean
- [ ] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [ ] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
