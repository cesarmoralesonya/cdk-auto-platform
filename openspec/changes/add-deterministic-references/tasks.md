## 1. Tests first

- [x] 1.1 Failing tests for the three requirements
- [x] 1.2 A guard test that the package carries no product string

## 2. Implementation

- [x] 2.1 `deterministic_name` with the prefix parameter and limit check
- [x] 2.2 `SsmArnPublisher` and `SsmArnReader`
- [x] 2.3 `grant_invoke_account_scoped`
- [x] 2.4 Update `docs/stack-pattern.md`

## 3. Verify

- [x] 3.1 `openspec validate add-deterministic-references` passes
- [x] 3.2 Snapshot of the two stacks together

## 4. Release

- [ ] 4.1 Minor release by the workflow
- [ ] 4.2 Fill the Log; merge and archive
