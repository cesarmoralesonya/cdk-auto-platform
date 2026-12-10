# serverless-composition Specification

## Purpose

TBD - created by archiving change add-serverless-composition. Update Purpose after archive.

## Requirements

### Requirement: Style and authentication are independent
The builder SHALL build every combination of style and valid authentication of the model.

#### Scenario: Matrix
- **WHEN** the six cells of style by authentication are built from one fixture
- **THEN** each synthesises and passes the auth aspect

#### Scenario: Invalid combination
- **WHEN** a meter alone is declared
- **THEN** the builder raises before any resource is built

### Requirement: Messaging follows the style
The builder SHALL create the messaging stack only for the `event_driven` style.

#### Scenario: Synchronous
- **WHEN** style is `synchronous`
- **THEN** no messaging stack and no queue exists

#### Scenario: Event driven
- **WHEN** style is `event_driven`
- **THEN** the messaging stack exists

### Requirement: An undeclared architecture is refused
The builder SHALL raise when the blueprint has no architecture.

#### Scenario: No architecture
- **WHEN** the builder is given a blueprint without one
- **THEN** it raises and names the argument

### Requirement: Existing tenants are unchanged
A serverless tenant without an architecture SHALL synthesise exactly as before.

#### Scenario: Upgrade
- **WHEN** a 1.2.0 fixture is synthesised with this version
- **THEN** the templates are equal

### Requirement: The limits are reported
The builder SHALL call the serverless limits report.

#### Scenario: Report
- **WHEN** a fixture is synthesised through the builder
- **THEN** the information annotation is present
