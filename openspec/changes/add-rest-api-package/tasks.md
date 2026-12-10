## 1. Tests first

- [ ] 1.1 Read both products' gateway code and the permission collapse; record in the Log what is generic; verify the Log names each item as in or out
- [x] 1.2 Failing tests for the six requirements; verify they fail for the right reason (depends: 1.1)

## 2. Implementation

- [x] 2.1 Package with stage, throttles and gateway responses (depends: 1.2); verify the throttle and CORS scenarios pass
- [x] 2.2 Strategy protocol, enrolment and the public lists (depends: 2.1); verify the authorization scenarios pass
- [x] 2.3 The aspect that fails synth on an unprotected method (depends: 2.2); verify the forgotten method scenario fails as intended
- [x] 2.4 Optional alarms (depends: 2.1); verify the alarms exist only when requested
- [x] 2.5 Docs with the 29 second and 10 MB limits and the new Region throttle note (depends: 2.2); verify each figure cites its source

## 3. Verify

- [x] 3.1 `openspec validate add-rest-api-package --strict --no-interactive` passes; verify the command output is clean
- [x] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [x] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
