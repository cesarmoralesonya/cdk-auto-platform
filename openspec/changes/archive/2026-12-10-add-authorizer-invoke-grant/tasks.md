## 1. Tests first

- [x] 1.1 Failing tests for the four requirements (authorizer ARN format, integration unchanged, coexistence, fail closed)

## 2. Implementation

- [x] 2.1 Private builder shared by both grants; existing behaviour unchanged
- [x] 2.2 `grant_authorizer_invoke_account_scoped`

## 3. Docs

- [x] 3.1 Update `docs/stack-pattern.md` with the two grants, the authorizer ARN format and the not verified note
- [x] 3.2 Merge the delta into `openspec/specs/stack-references` when the change is archived after merge

## 4. Verify

- [x] 4.1 `openspec validate add-authorizer-invoke-grant` passes where the CLI is available
- [x] 4.2 Test suite for deterministic_references and composition passes
- [ ] 4.3 Real acceptance by API Gateway: NOT verified here (needs an AWS account); confirmed by the first consumer deploy

## 5. Release

- [ ] 5.1 Version bump and release by the owner, not in this change
