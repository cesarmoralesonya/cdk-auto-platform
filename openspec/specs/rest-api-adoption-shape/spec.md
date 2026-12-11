# rest-api-adoption-shape Specification

## Purpose

What the library REST API package does and does not reproduce of a consumer's hand built API, pinned by tests that synthesise the product API stack and the library equivalent, so an adoption decision rests on measured differences rather than on the premise.

## Requirements

### Requirement: A function imported from a token ARN is granted no permission by the API
`RestApiPackage` SHALL add no `AWS::Lambda::Permission` for a function whose ARN is an unresolved token, in `per_route` and in `per_function`, so an adopter whose invoke grant lives in another stack sees none in the API stack.

#### Scenario: Both modes, two features
- **WHEN** two features are enrolled with functions built by `from_function_attributes` with an SSM parameter value as ARN (the token ARN alone is what removes the permissions, with `skip_permissions` true or false), in each mode
- **THEN** the template holds zero `AWS::Lambda::Permission` and the two modes render equal templates

#### Scenario: The authorizer function
- **WHEN** the authorizer function is imported the same way
- **THEN** no permission whose id names the authorizer is rendered either

#### Scenario: A literal ARN is the contrast
- **WHEN** the same three route functions and the authorizer function are given a literal ARN of the stack's account
- **THEN** 7 permissions are rendered in `per_route` (two per route for three routes, plus the authorizer's) and 4 in `per_function`

### Requirement: An authorizer with no identity source and a TTL of 0 renders the product shape
`LambdaAuthorizerPug` SHALL accept `identity_sources=()` with `cache_ttl_seconds=0` and render `AuthorizerResultTtlInSeconds` 0, `IdentitySource` as the empty string and `Type` `REQUEST`, equal to a request authorizer built by hand with no identity source and a TTL of 0.

#### Scenario: Properties
- **WHEN** the authorizer is built with a literal `name` and a `logical_id`
- **THEN** its properties are `AuthorizerResultTtlInSeconds 0`, `IdentitySource ""`, `Type REQUEST`, the literal `Name`, with no `AuthorizerCredentials`, and its logical id is the one given

#### Scenario: Equal to a hand built authorizer
- **WHEN** the properties are compared with a `RequestAuthorizer(identity_sources=[], results_cache_ttl=0)` of the same name and handler, ignoring `RestApiId`
- **THEN** they are equal

#### Scenario: The fail mode record is the one extra
- **WHEN** the authorizer resource is read
- **THEN** it carries `Metadata.FailMode` and a hand built authorizer does not

#### Scenario: A cache still needs a source
- **WHEN** a decision has a TTL above 0 and no identity source
- **THEN** construction raises and names `identity_sources`
