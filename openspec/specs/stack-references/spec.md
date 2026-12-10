# stack-references Specification

## Purpose

Let one stack reference a resource in another by a deterministic name or an SSM parameter, never by a
CloudFormation export, so stacks stay independently deployable and changeable.

## Requirements

### Requirement: Names are deterministic and checked
`deterministic_name` SHALL return the same name for the same input and SHALL raise when the result exceeds the service limit or contains a character the service refuses.

#### Scenario: Stable
- **WHEN** the same tenant and parts twice
- **THEN** the same name

#### Scenario: Too long
- **WHEN** parts that exceed the limit passed as a parameter
- **THEN** raises with the limit and the length

### Requirement: The SSM hand off creates no export
Publishing and reading an ARN SHALL use a parameter and SHALL not create a CloudFormation export.

#### Scenario: No export
- **WHEN** a publisher and a reader synthesised
- **THEN** neither template has an `Outputs` export for the value

### Requirement: The invoke grant is scoped
`grant_invoke_account_scoped` SHALL limit the source to the account and region.

#### Scenario: Scope
- **WHEN** the synthesised permission
- **THEN** its source ARN names the account and region and no wildcard account
