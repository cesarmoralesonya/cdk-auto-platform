## 1. Tests first

- [x] 1.1 Failing tests for the four requirements, including the default-template pin
- [x] 1.2 A test that renders the iden-q shape (HMAC_256 and ML_DSA_44, alias, description, retain) against a hand-built `kms.Key`

## 2. Implementation

- [x] 2.1 `logical_id` and `alias_logical_id` with their validation
- [x] 2.2 `None` for `enable_key_rotation` and `pending_window_days`, defaults unchanged
- [x] 2.3 `include_public_key` on `grant_verify`
- [x] 2.4 Docs for the three options and the uniqueness note

## 3. Verify

- [x] 3.1 `openspec validate split-key-deployed-key-options --strict` passes
- [ ] 3.2 The whole suite passes against `aws-cdk-lib` 2.235.1 and the current one
  - Current `aws-cdk-lib` 2.278.0: 841 passed. 2.235.1: the same 3 tests fail with and without this change (Edwards25519 spec, two unrelated tests); the 15 new tests pass.
  - Open on purpose: the suite passes on `aws-cdk-lib` 2.278.0 (841 passed), and on 2.235.1 the same 3 tests fail with and without this change (the Edwards25519 spec and two unrelated tests), so the box as written, a whole suite pass on both versions, is not met. Checked by the owner, who decides whether the older CDK pin still matters.

## 4. Release

- [x] 4.1 Minor release by the workflow
  - Ticked on the version commit: the box names only the workflow.
- [x] 4.2 Fill the Log; merge and archive
