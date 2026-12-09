## ADDED Requirements

### Requirement: Constructs are tested by their synthesised output
Each construct SHALL have a test that synthesises it inside a stack and asserts on the template.

#### Scenario: Harness works
- **WHEN** the suite runs in CI on Python 3.12
- **THEN** the smoke tests pass and a failing assertion fails the build

#### Scenario: OpenSpec validates
- **WHEN** a pull request changes `openspec/`
- **THEN** CI runs `openspec validate` for the changed change and fails on error
