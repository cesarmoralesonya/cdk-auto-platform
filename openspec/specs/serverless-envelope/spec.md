# serverless-envelope Specification

## Purpose

Report, at synth, the cost and the binding limit of a declared serverless workload against the recorded AWS service limits, so a design that cannot carry its load is caught before deploy.

## Requirements

### Requirement: A workload is declared, never defaulted
A `ServerlessWorkload` SHALL require users, requests per user, peak and burst per second, the command and authorizer profiles, the authorizer cache TTL and the mechanism, and SHALL refuse a missing or non positive value naming the field.

#### Scenario: Missing peak
- **WHEN** a workload is built without a peak
- **THEN** construction raises and names the peak field

#### Scenario: Non positive value
- **WHEN** a workload declares zero requests per user
- **THEN** construction raises and names the field

### Requirement: The cost lines follow the mechanism
The evaluation SHALL include an identity cost only for a Cognito mechanism and SHALL include the authorizer cost whenever an authorizer is declared.

#### Scenario: Custom authorizer
- **WHEN** the mechanism is a custom authorizer at 1,000,000 users
- **THEN** no Cognito line is printed and the authorizer line is

#### Scenario: Cognito Essentials
- **WHEN** the mechanism is Cognito Essentials at 1,000,000 users
- **THEN** the identity line equals the Essentials cost of the recorded constants

### Requirement: The binding limit is named
The evaluation SHALL report, for every limit that applies, the declared value, the limit, the percentage used and the verdict, and SHALL name the limit with the highest percentage and the users it implies at the same profile.

#### Scenario: Concurrency binds first
- **WHEN** the declared peak is 1,000 per second, the profile is 170 ms and the budget is 800
- **THEN** the binding limit is concurrency at about 4,700 requests per second

#### Scenario: Authorizer cached
- **WHEN** the authorizer cache TTL is above zero
- **THEN** the concurrency estimate counts the authorizer only for the share of misses the workload declares, and says so

### Requirement: Eighty percent warns
A limit at 80 percent or more of its value, and not above it, SHALL add a warning annotation naming the limit, the declared value and the limit.

#### Scenario: At the threshold
- **WHEN** the declared peak is 4,000 per second against a burst of 5,000
- **THEN** a warning names the burst limit

### Requirement: Above a limit the synth refuses
A limit above 100 percent SHALL raise at synth naming the limit, the declared value and the limit, unless `raised_limits` names it with a new value and a non blank reason.

#### Scenario: Over the key limit
- **WHEN** the workload declares 10,001 API keys
- **THEN** synth raises naming the API key limit

#### Scenario: Raised with a reason
- **WHEN** the workload raises the concurrency limit to 3,000 with a reason
- **THEN** the evaluation uses 3,000 and prints the reason

#### Scenario: Raised without a reason
- **WHEN** a raised limit has a blank reason
- **THEN** construction raises

### Requirement: Fixed monthly lines are the product's
The report SHALL add each declared fixed monthly line to the monthly total with its name, and the library SHALL declare none by default.

#### Scenario: A declared line
- **WHEN** a workload declares a line of 37 USD named streams
- **THEN** the total includes it and the annotation names it

### Requirement: The template is unchanged
The envelope SHALL NOT change the synthesised template, and a refusal SHALL leave the app as it was.

#### Scenario: Template equality
- **WHEN** a fixture is synthesised with and without the envelope
- **THEN** the templates are equal

#### Scenario: Builder refusal
- **WHEN** the builder is given a workload over a limit
- **THEN** no stack is left in the app

### Requirement: Stale constants name the refresh
The stale warning SHALL name the constant, its date, its source and the refresh task in `docs/serverless-limits.md`.

#### Scenario: Stale
- **WHEN** a constant is 181 days old
- **THEN** the warning names the constant and the refresh task
