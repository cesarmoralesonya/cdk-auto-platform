## 1. Tests first

- [x] 1.1 Pin the default template: the permission logical ids and properties of a two feature enrolment
- [x] 1.2 Failing tests for the per function mode, the unchanged remainder, the validation and the imported function

## 2. Implementation

- [x] 2.1 `invoke_permissions` in `Settings` with validation
- [x] 2.2 The per function mode in `RestApiPackage`, default path untouched
- [x] 2.3 Docs: both forms, what each allows, the migration of a deployed stack

## 3. Verify

- [x] 3.1 `openspec validate collapse-rest-api-invoke-permissions --strict` passes
- [x] 3.2 The whole suite passes

## 4. Gate

- [ ] 4.1 Corner case and security reports committed under `openspec/`
  - Not done and not ticked retroactively. No corner case or security report exists under this folder; PR 54, PR 55 and PR 56 added tests for corner cases but are not those reports. Missing: the two reports. Checked by the owner, who decides whether a retroactive review is wanted.
- [x] 4.2 Reviewed and merged by the owner; no version bump or release in this change
  - Ticked on evidence: PR 49 was merged by the owner (commit f05c513) and changed no version. The code shipped later, in 2.4.0 (`545413f`, `Version updated from 2.3.0 to 2.4.0`), by the release workflow.
