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
- [ ] 4.2 Reviewed and merged by the owner; no version bump or release in this change
