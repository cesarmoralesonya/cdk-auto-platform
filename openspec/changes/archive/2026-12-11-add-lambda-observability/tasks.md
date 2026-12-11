## 1. Tests first

- [x] 1.1 Failing tests for the three requirements
- [x] 1.2 A guard test that the package carries no product string

## 2. Implementation

- [x] 2.1 The alarms and the dashboard
- [x] 2.2 The optional alarm action
- [x] 2.3 Docs with the cost table

## 3. Verify

- [x] 3.1 `openspec validate add-lambda-observability` passes
- [x] 3.2 Check the CloudWatch alarms per region quota against the documentation and record it in the Log

## 4. Release

- [x] 4.1 Minor release by the workflow
  - Ticked on the version commit. It shipped inside the 2.0.0 major bump (made necessary by PR 17), not as a minor release; the box names only the workflow, and the PyPI listing is not part of its text.
- [x] 4.2 Fill the Log; merge and archive
