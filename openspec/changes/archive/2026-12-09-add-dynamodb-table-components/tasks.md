## 1. Tests first

- [x] 1.1 Failing tests for house defaults per environment
- [x] 1.2 Failing tests for logical ID preservation, using a consumer shaped scope and id
- [x] 1.3 Failing tests for the three index limit errors and their wording
- [x] 1.4 Failing tests for the mode lock, including a missing manifest on first deploy and specs and manifest
  edited together
- [x] 1.5 Failing test with the ltzvf `TableSchema` as the contract

## 2. Implementation

- [x] 2.1 `TableSpec`, `TableSchemaLike`, `DynamoTable` (a `dynamodb.Table` subclass, no wrapper construct)
- [x] 2.2 `MultiTable`, `SingleTable` (functions), `check_against_manifest` taking the base manifest
- [x] 2.3 `docs/dynamodb-tables.md`: the limits, why they exist, how to ship several indexes safely, the manifest and
  the `describe-table` verification command

## 3. Verify

- [ ] 3.1 (deferred to adopt-table-components, needs the iden-q inventory) Synthesise a stack shaped like iden-q `DatabaseStack` (same scope and construct ids) with the 14 specs:
  14 tables, 23 GSIs, and the 14 logical IDs equal to the ones pinned in iden-q's inventory
- [x] 3.2 Synthesise the xtellaris shape (single, 6 GSIs)
- [x] 3.3 `openspec validate add-dynamodb-table-components` passes

## 4. Release

- [ ] 4.1 (deferred) Bump, publish to PyPI, record the exact version in `adopt-table-components`
- [x] 4.2 Fill the Log in `design.md`; merge and archive
