## 1. Tests first

- [x] 1.1 Failing tests for the four scenarios above, plus a snapshot of the logical ids
- [x] 1.2 A guard test that the package carries no product or account string

## 2. Implementation

- [x] 2.1 `repositories` and `environments` validation with the migration message
- [x] 2.2 The `sub` condition in the trust document
- [x] 2.3 Changelog migration note and docs

## 3. Verify

- [x] 3.1 `openspec validate scope-github-oidc-trust` passes
- [x] 3.2 Confirm in the CloudFormation documentation that updating `AssumeRolePolicyDocument` needs no replacement, and say so in the design Log
- [x] 3.3 Write the IAM simulation command the owner runs against a real role (not run here)

## 4. Release

- [ ] 4.1 Bump to 2.0.0 and publish by the library's release workflow
  - Open: the bump to 2.0.0 is evidenced (`ed94b6a`, `Version updated from 1.2.0 to 2.0.0`, by the release workflow), but the other half of the box, the publication, needs the PyPI listing, which cannot be checked from this environment. Checked by the owner.
- [x] 4.2 Fill the Log in `design.md`; merge and archive
