# lambda-build-context Specification

## Purpose

Derive the asset exclusions of a Lambda image from its Dockerfile, so editing one file rebuilds only the images that need it.

## Requirements

### Requirement: Exclusions follow the Dockerfile
`lambda_context_exclusions` SHALL exclude every path the Dockerfile does not name.

#### Scenario: Unrelated file
- **WHEN** a file outside the sources changes
- **THEN** the asset hash does not change

#### Scenario: Source file
- **WHEN** a named source changes
- **THEN** the asset hash changes

### Requirement: Escaping paths are refused
A source that resolves outside the root SHALL raise.

#### Scenario: Parent path
- **WHEN** `COPY ../secrets /x`
- **THEN** raises and names the path

### Requirement: A whole context copy is explicit
`COPY . .` SHALL return no exclusions and SHALL not raise.

#### Scenario: Whole copy
- **WHEN** a Dockerfile with `COPY . .`
- **THEN** an empty list
