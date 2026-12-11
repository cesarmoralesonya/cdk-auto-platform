# cognito-authorizer Specification

## Purpose

Authorize a REST API with an Amazon Cognito user pool, failing at synth when the pool is missing, so no endpoint is ever deployed public by accident.

## Requirements

### Requirement: A missing pool raises
The pug SHALL raise at synth when no user pool reference is given, and SHALL NOT deploy an API without the authorizer.

#### Scenario: No pool
- **WHEN** the pug is built without a pool
- **THEN** construction raises, names the argument and shows the call

#### Scenario: Empty id
- **WHEN** the pug is built with an empty pool id
- **THEN** construction raises

#### Scenario: Pool given
- **WHEN** the pug is built with a pool
- **THEN** an authorizer of type COGNITO_USER_POOLS is synthesised

### Requirement: Every protected method uses the authorizer
Every method that is not public SHALL use the authorizer with authorization type COGNITO.

#### Scenario: Protected method
- **WHEN** the strategy is applied to the REST API fixture
- **THEN** every non public method references the authorizer

#### Scenario: Public method
- **WHEN** a method is in the public list
- **THEN** it has no authorizer

### Requirement: The cache TTL is explicit
The cache TTL SHALL be a required argument between 0 and 3600 seconds.

#### Scenario: Missing TTL
- **WHEN** the pug is built without a TTL
- **THEN** construction raises

#### Scenario: Out of range
- **WHEN** a TTL of 4000 seconds is given
- **THEN** construction raises and quotes the maximum

### Requirement: Notices are annotations
The pug SHALL NOT print to standard output.

#### Scenario: No print
- **WHEN** the pug is built in a test that captures output
- **THEN** nothing is printed
