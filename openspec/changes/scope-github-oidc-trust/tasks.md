## 1. Tests first

- [ ] 1.1 Failing tests for the four scenarios above, plus a snapshot of the logical ids
- [ ] 1.2 A guard test that the package carries no product or account string

## 2. Implementation

- [ ] 2.1 `repositories` and `environments` validation with the migration message
- [ ] 2.2 The `sub` condition in the trust document
- [ ] 2.3 Changelog migration note and docs

## 3. Verify

- [ ] 3.1 `openspec validate scope-github-oidc-trust` passes
- [ ] 3.2 Confirm in the CloudFormation documentation that updating `AssumeRolePolicyDocument` needs no replacement, and say so in the design Log
- [ ] 3.3 Write the IAM simulation command the owner runs against a real role (not run here)

## 4. Release

- [ ] 4.1 Bump to 2.0.0 and publish by the library's release workflow
- [ ] 4.2 Fill the Log in `design.md`; merge and archive
