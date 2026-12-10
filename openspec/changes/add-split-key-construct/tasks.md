## 1. Tests first

- [x] 1.1 Confirm which key specs the pinned CDK supports (HMAC, asymmetric signing, post quantum) and record it in the design Log
- [x] 1.2 Failing tests for the three requirements
- [x] 1.3 A guard test that the package carries no product string

## 2. Implementation

- [x] 2.1 `SplitKey` with the spec allow list
- [x] 2.2 `grant_sign` and `grant_verify`
- [x] 2.3 Docs with rotation and cost notes

## 3. Verify

- [x] 3.1 `openspec validate add-split-key-construct` passes
- [x] 3.2 Read the live KMS rate for the chosen operations and update the cost table
- [x] 3.3 Write the IAM simulation commands for the signer and the verifier roles (the owner runs them)

## 4. Release

- [ ] 4.1 Minor release by the workflow
- [ ] 4.2 Fill the Log; merge and archive
