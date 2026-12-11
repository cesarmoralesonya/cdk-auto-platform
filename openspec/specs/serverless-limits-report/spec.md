# serverless-limits-report Specification

## Purpose

Report the cost and quota limits of a serverless stack at synth, with every figure carrying a source and a date and a warning when it goes stale.

## Requirements

### Requirement: Every constant carries its source and date
Each limit or price constant SHALL carry a unit, a source URL and the date it was read.

#### Scenario: Complete constant
- **WHEN** the constants module is loaded
- **THEN** every constant has a non empty unit, an https source URL and a date

#### Scenario: Missing source
- **WHEN** a constant is declared without a source
- **THEN** the guard test fails and names it

### Requirement: Synth reports the serverless limits
Synthesising a serverless tenant that uses the report SHALL add one information annotation with the cost per million requests, the identity cost at the assumed user count, the crossover volume and the account limits, each with its assumption.

#### Scenario: Report present
- **WHEN** a serverless fixture is synthesised with the report
- **THEN** the stack carries the information annotation with those figures

#### Scenario: Tenant without a blueprint
- **WHEN** a serverless tenant without the report is synthesised
- **THEN** no annotation is added and the output is unchanged

### Requirement: Stale numbers warn
A constant read more than 180 days before synth SHALL add a warning annotation that names the constant, its date and its source.

#### Scenario: Fresh
- **WHEN** every constant is 30 days old
- **THEN** only the information annotation is present

#### Scenario: Stale
- **WHEN** a constant is 181 days old
- **THEN** a warning annotation names it

### Requirement: The template is unchanged
The report SHALL NOT change the synthesised template.

#### Scenario: Template equality
- **WHEN** a fixture is synthesised with and without the report
- **THEN** the two templates are equal
