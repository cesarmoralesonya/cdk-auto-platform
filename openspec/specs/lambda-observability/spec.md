# lambda-observability Specification

## Purpose

Give each Lambda function alarms and a dashboard, so errors and throttles are visible without opening a log group.

## Requirements

### Requirement: Every function is covered
For each function the construct SHALL create an errors, a throttles and a duration alarm.

#### Scenario: Three alarms
- **WHEN** two functions
- **THEN** six alarms and one dashboard exist

### Requirement: Ambiguous input fails closed
An empty list or two functions with the same name SHALL raise.

#### Scenario: Empty
- **WHEN** an empty list
- **THEN** raises and says nothing to monitor

#### Scenario: Duplicate
- **WHEN** two functions named alike
- **THEN** raises and names the duplicate

### Requirement: Tracing is left alone
The construct SHALL not change a function's tracing setting.

#### Scenario: Unchanged
- **WHEN** a function with tracing active
- **THEN** its synthesised tracing configuration is unchanged
