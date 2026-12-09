## 1. Tests first

- [ ] 1.1 Failing tests for house defaults per environment
- [ ] 1.2 Failing tests for logical ID preservation, using a consumer shaped scope and id
- [ ] 1.3 Failing tests for the three index limit errors and their wording
- [ ] 1.4 Failing tests for the mode lock, including a missing manifest on first deploy
- [ ] 1.5 Failing test with the ltzvf `TableSchema` as the contract

## 2. Implementation

- [ ] 2.1 `TableSpec`, `TableSchemaLike`, `DynamoTable`
- [ ] 2.2 `MultiTable`, `SingleTable`, manifest reader and checks
- [ ] 2.3 `docs/dynamodb-tables.md`: the limits, why they exist, how to ship several indexes safely, the manifest and
  the `describe-table` verification command

## 3. Verify

- [ ] 3.1 Synthesise a stack shaped like iden-q `DatabaseStack` with the 14 specs: 14 tables, 23 GSIs, the pinned
  logical IDs
- [ ] 3.2 Synthesise the xtellaris shape (single, 6 GSIs)
- [ ] 3.3 `openspec validate add-dynamodb-table-components` passes

## 4. Release

- [ ] 4.1 Bump, publish to PyPI, record the exact version in `adopt-table-components`
- [ ] 4.2 Fill the Log in `design.md`; merge and archive
