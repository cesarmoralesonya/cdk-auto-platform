# observability-options Specification

## Purpose

Let LambdaObservability reproduce the alarm kinds, construct ids and names of alarms a product already deployed, so adopting the construct does not replace alarms in an account.

## Requirements

### Requirement: Defaults keep the published output
A `LambdaObservability` built without the new options SHALL synthesise the same template as 2.4.0.

#### Scenario: Default equality
- **WHEN** a fixture is synthesised with no options
- **THEN** the template equals the 2.4.0 template

### Requirement: Alarm kinds are chosen explicitly
The construct SHALL accept the list of alarm kinds to create, SHALL require at least one, and SHALL raise on an unknown kind naming the valid ones.

#### Scenario: Subset
- **WHEN** only the error and throttle kinds are requested
- **THEN** no duration alarm exists

#### Scenario: Empty list
- **WHEN** an empty list is passed
- **THEN** the construct raises and says at least one kind is required

#### Scenario: Unknown kind
- **WHEN** a kind named latency is passed
- **THEN** the construct raises and lists the valid kinds

### Requirement: Ids and names can reproduce a deployed set
The construct SHALL accept a construct id per alarm kind and a name function, and SHALL refuse a name that is blank, too long for CloudWatch or already used.

#### Scenario: Reproduced names
- **WHEN** the name function returns the product's existing name
- **THEN** the alarm has that name and the logical id given

#### Scenario: Collision
- **WHEN** two alarms resolve to the same name
- **THEN** the construct raises naming both
