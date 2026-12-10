## 1. Tests first

- [ ] 1.1 Read iden-q `domain_events` and record what is generic; verify the Log names each item as in or out
- [x] 1.2 Failing tests for the five requirements (depends: 1.1); verify they fail for the right reason

## 2. Implementation

- [x] 2.1 Topic, queues, filters and dead letter queues (depends: 1.2); verify the queue scenarios pass
- [x] 2.2 Encryption, event sources and the opt in alarm (depends: 2.1); verify the encryption and alarm scenarios pass
- [x] 2.3 Docs with the at least once rule and the SQS limits cited (depends: 2.2); verify each figure cites its source

## 3. Verify

- [x] 3.1 `openspec validate add-domain-events-package --strict --no-interactive` passes; verify the command output is clean
- [x] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
- [x] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
