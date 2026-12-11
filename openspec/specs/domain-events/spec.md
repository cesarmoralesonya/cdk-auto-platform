# domain-events Specification

## Purpose

Provide the event driven building blocks: a topic, queues with subscription filters, dead letter queues with a bounded retry, encryption and optional alarms.

## Requirements

### Requirement: Every consumer queue has a dead letter queue
The package SHALL create a dead letter queue and a `maxReceiveCount` for every consumer queue, both required.

#### Scenario: Missing count
- **WHEN** a consumer is declared without a `maxReceiveCount`
- **THEN** construction raises

#### Scenario: Complete
- **WHEN** a consumer is declared with both
- **THEN** the queue has a redrive policy to its dead letter queue

### Requirement: Queues are filtered by event type
A consumer SHALL receive only the event types it declares.

#### Scenario: Filter
- **WHEN** a consumer declares two event types
- **THEN** its subscription has a filter policy on exactly those two

### Requirement: Queues are encrypted
Every queue SHALL be encrypted, with a managed key unless a key is given.

#### Scenario: Default
- **WHEN** a consumer is built with no key
- **THEN** the queue uses managed encryption

#### Scenario: Given key
- **WHEN** a key is given
- **THEN** the queue uses it

### Requirement: The alarm is opt in
A dead letter queue depth alarm SHALL exist only when requested.

#### Scenario: Not requested
- **WHEN** the package is built without the option
- **THEN** no alarm is created

#### Scenario: Requested
- **WHEN** the option is set
- **THEN** one alarm per dead letter queue exists

### Requirement: Ids are stable
Logical ids SHALL come from parameters.

#### Scenario: Adopter ids
- **WHEN** the package is built with ids from a product fixture
- **THEN** the synthesised ids equal the fixture's
