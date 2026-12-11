# serverless-stack-layout Specification

## Purpose

Provide the five base stacks of a serverless platform (persistence, messaging, compute, API, observability) and a builder that fixes their dependency order.

## Requirements

### Requirement: One stack per concern
`ServerlessStacks.build` SHALL create one stack for each requested concern and none for a concern that was not requested.

#### Scenario: Two concerns
- **WHEN** persistence and compute are requested
- **THEN** the app holds exactly those two stacks

#### Scenario: Unknown concern
- **WHEN** a concern name outside the five is requested
- **THEN** the builder raises and lists the valid ones

### Requirement: The dependency order is fixed
The builder SHALL make compute depend on persistence and messaging, API depend on compute, and leave observability independent.

#### Scenario: Order
- **WHEN** all five concerns are built
- **THEN** `cdk list` shows persistence and messaging before compute and compute before API

#### Scenario: Missing prerequisite
- **WHEN** API is requested without compute
- **THEN** the builder raises and names the missing concern

### Requirement: No CloudFormation exports
A stack of the layout SHALL NOT declare a CloudFormation export.

#### Scenario: Export check
- **WHEN** a fixture of all five stacks is synthesised
- **THEN** no template has an Output with an export name

### Requirement: The layout is guarded
A stack module outside `stacks/<kind>/<concern>_stack` SHALL fail the layout guard.

#### Scenario: Misplaced stack
- **WHEN** a stack class is added outside the layout
- **THEN** the guard test fails and names the file
