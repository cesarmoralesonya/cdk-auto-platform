# serverless-auth-model Specification

## Purpose

Model the authentication of a serverless API as a typed declaration with validated rules, so only valid combinations of authenticator and meter can be built.

## Requirements

### Requirement: Every route group has exactly one authenticator
An `AuthSpec` SHALL give every route group exactly one authenticator among `cognito`, `custom-authorizer` and `public`.

#### Scenario: Group with none
- **WHEN** a route group is built with no authenticator
- **THEN** construction raises, names the group and lists the valid authenticators

#### Scenario: Group with two
- **WHEN** a route group is built with `cognito` and `custom-authorizer`
- **THEN** construction raises and says one authorizer per method is the rule

#### Scenario: Public group
- **WHEN** a route group is built as `public` with a throttle declared
- **THEN** the spec is valid

### Requirement: An API without authentication is refused
An `AuthSpec` with no route groups, or a route that no group covers, SHALL raise at construction and name the uncovered route.

#### Scenario: No groups
- **WHEN** an `AuthSpec` is built with no groups
- **THEN** construction raises, saying that an API with no declared authentication is refused

#### Scenario: Uncovered route
- **WHEN** a route is checked against a spec whose groups do not match it
- **THEN** the check raises and names the route

### Requirement: A meter never stands alone
`usage-plan` SHALL be valid only on a group that also has an authenticator, or on a `public` group that declares the plan as abuse protection.

#### Scenario: Meter alone
- **WHEN** a group has `usage-plan` and no authenticator
- **THEN** construction raises and says a key identifies and meters but does not authenticate

#### Scenario: Meter on public
- **WHEN** a `public` group declares `usage-plan` as abuse protection
- **THEN** the spec is valid

#### Scenario: Meter on authenticated
- **WHEN** a group has `custom-authorizer` and `usage-plan`
- **THEN** the spec is valid

### Requirement: The key source is consistent with the authenticator
Key source `authorizer` SHALL be valid only on a group whose authenticator is `custom-authorizer`.

#### Scenario: Authorizer source on a user pool
- **WHEN** a group has `cognito`, `usage-plan` and key source `authorizer`
- **THEN** construction raises and offers key source `header`

### Requirement: The authorizer decisions are explicit
A `custom-authorizer` SHALL take a cache TTL between 0 and 3600 seconds and a fail mode, with no default; fail mode `open` SHALL carry a reason and a bound.

#### Scenario: No fail mode
- **WHEN** a `custom-authorizer` is built without a fail mode
- **THEN** construction raises

#### Scenario: Open without a bound
- **WHEN** fail mode `open` is given a reason and no bound
- **THEN** construction raises and asks for the bound

#### Scenario: TTL above the maximum
- **WHEN** a cache TTL of 3601 seconds is given
- **THEN** construction raises and quotes the 3600 second maximum

### Requirement: A key value is never accepted
No type of the model SHALL accept an API key value.

#### Scenario: Key value passed
- **WHEN** a caller passes `api_key_value` to a group
- **THEN** construction raises a `TypeError` because the argument does not exist
