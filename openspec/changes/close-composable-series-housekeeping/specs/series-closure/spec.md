## ADDED Requirements

### Requirement: A closed change names its evidence
A change SHALL be archived only when each release task names the version commit that shipped it and each task that could not be verified says why.

#### Scenario: Release evidence
- **WHEN** a folder is archived
- **THEN** its Log names the version commit and every unticked box has a reason

#### Scenario: Unverifiable box
- **WHEN** the PyPI listing cannot be checked
- **THEN** the box stays open and the Log names who checks it

### Requirement: The documents say what is not proved
The composition document SHALL state which interchangeability cell is proved by fixture only and why.

#### Scenario: Cognito cell
- **WHEN** a reader opens the composition document
- **THEN** it says the synchronous plus Cognito cell is proved by fixture because xtellaris is read only

### Requirement: The suite of specs validates
`openspec validate --all --strict` SHALL pass after the archive.

#### Scenario: Validation
- **WHEN** the command runs on the branch
- **THEN** it exits 0
