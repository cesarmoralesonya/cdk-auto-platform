# rest-api Specification

## Purpose

Provide the REST API package with a stage, throttles, gateway responses, per feature routes and authorization as a required strategy, so an unprotected method fails at synth.

## Requirements

### Requirement: Authorization is required
`RestApiPackage` SHALL refuse to build without an authorization strategy.

#### Scenario: No strategy
- **WHEN** the package is built without an authorization strategy
- **THEN** construction raises and says an API with no authorization is refused

#### Scenario: With strategy
- **WHEN** the package is built with a strategy
- **THEN** every protected method carries that authorization

### Requirement: Throttles are required
The stage throttle rate and burst SHALL be required arguments.

#### Scenario: Missing throttle
- **WHEN** the package is built without a stage throttle
- **THEN** construction raises and names the argument

### Requirement: Unprotected methods fail synth
A method that has no authorization and is not in the public list SHALL fail synth and be named.

#### Scenario: Forgotten method
- **WHEN** a method is added with no authorization and not in the public list
- **THEN** synth fails and names the method

#### Scenario: Declared public
- **WHEN** the same method is in the public list
- **THEN** synth succeeds

### Requirement: Unlisted features are protected
A feature that is not in the public lists SHALL be enrolled behind the authorization.

#### Scenario: Feature absent from the list
- **WHEN** a feature is enrolled and absent from the public lists
- **THEN** its proxy route carries the authorization

### Requirement: Gateway errors carry CORS
Gateway error responses for authorizer failures and throttling SHALL carry the CORS headers.

#### Scenario: 401 and 429
- **WHEN** the template is synthesised
- **THEN** the 401 and 429 gateway responses carry `Access-Control-Allow-Origin`

### Requirement: Logical ids are stable
The logical ids of the API, stage and authorizer SHALL come from the construct id parameters.

#### Scenario: Adopter ids
- **WHEN** the package is built with ids copied from a product fixture
- **THEN** the synthesised logical ids equal the fixture's
