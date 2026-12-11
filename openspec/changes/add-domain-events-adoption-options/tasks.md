## 1. Tests first

- [x] 1.1 Failing tests for the four requirements; verify they fail for the right reason
- [x] 1.2 Re-read the property table of the adoption change against 2.4.0; verify each difference maps to an option or to E7

## 2. Implementation

- [x] 2.1 Consumerless topic (depends: 1.1); verify the scenario passes
- [x] 2.2 `display_name` and `max_batching_window` with range checks (depends: 2.1); verify the scenarios pass
- [x] 2.3 Subscription dependency on the queue policy (depends: 2.1); verify the dependency scenario passes
- [x] 2.4 The two hardening flags (depends: 2.3); verify default equality and the waived scenario pass
- [x] 2.5 Document the options and the migration aid status of the flags (depends: 2.4); verify the document names every option

## 3. Verify

- [x] 3.1 `openspec validate add-domain-events-adoption-options --strict --no-interactive` passes; verify the output is clean
- [x] 3.2 Synthesise a default fixture and compare with 2.4.0; verify the only difference is the subscription dependency
- [x] 3.3 Corner case and security reports committed; verify both record PASS
- [x] 3.4 IAM simulation commands for the unchanged publisher and poller grants; verify each lists allowed actions and one denied

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes
