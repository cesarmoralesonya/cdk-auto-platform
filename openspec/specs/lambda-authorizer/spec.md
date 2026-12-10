# lambda-authorizer Specification

## Purpose

The request authorizer backed by a function, offered as an authorization strategy for the REST API package. It makes the cache TTL, the identity sources, the fail mode and the authorizer id explicit decisions of the consumer, never defaults, and scopes the invoke permission to the one authorizer.

## Requirements

### Requirement: Cache and identity sources are consistent
The pug SHALL require a cache TTL between 0 and 3600 seconds, and SHALL allow an empty identity source list only with a TTL of 0.

#### Scenario: Empty sources with a TTL
- **WHEN** identity sources are empty and the TTL is 300
- **THEN** construction raises and explains the cache key

#### Scenario: iden-q shape
- **WHEN** identity sources are empty and the TTL is 0
- **THEN** a REQUEST authorizer is synthesised with no identity source and no cache

#### Scenario: Header source
- **WHEN** identity sources name one header and the TTL is 300
- **THEN** the authorizer caches on that header

### Requirement: The fail mode is declared
The pug SHALL require a fail mode, and mode `open` SHALL carry a reason and a bound that appear in the authorizer description.

#### Scenario: No mode
- **WHEN** the pug is built with no fail mode
- **THEN** construction raises

#### Scenario: Open
- **WHEN** mode `open` is given a reason and a bound
- **THEN** both appear in the authorizer description

### Requirement: The invoke permission is scoped to the authorizer
The function permission SHALL name the authorizer as the source and SHALL NOT be created per method.

#### Scenario: One permission
- **WHEN** an API with 20 methods is synthesised
- **THEN** there is one permission for the authorizer

### Requirement: The authorizer id is stable
The authorizer logical id SHALL come from a parameter.

#### Scenario: Adopter id
- **WHEN** the pug is built with an id taken from a product fixture
- **THEN** the logical id equals it
