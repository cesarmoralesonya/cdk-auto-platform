# domain-events-options Specification

## Purpose

Let the DomainEvents package adopt a topic, queues and policies that a product already deployed by hand, with opt in options for the layout and hardening differences, so adoption changes nothing in a deployed account.

## Requirements

### Requirement: A topic may have no consumer
`DomainEvents` SHALL accept a topic declaration with zero consumers and SHALL still grant its publishers.

#### Scenario: Consumerless topic
- **WHEN** a topic is declared with no consumer
- **THEN** the topic exists, the publisher grant exists and no queue is created

### Requirement: Display name and batching window are options
The topic SHALL accept a `display_name` and the consumer SHALL accept `max_batching_window` in seconds, and a negative or above 300 value SHALL be refused.

#### Scenario: Reproduced values
- **WHEN** display name `iam domain events` and a window of 5 are given
- **THEN** the topic and event source mapping carry them

#### Scenario: Out of range
- **WHEN** a window of 301 is given
- **THEN** the construct raises naming the field

### Requirement: A subscription depends on its queue policy
Each subscription SHALL depend on its queue policy so the creation order is fixed.

#### Scenario: Dependency present
- **WHEN** a consumer is declared
- **THEN** the subscription resource lists the queue policy in `DependsOn`

### Requirement: Hardening is on by default and can be waived by name
The TLS only policies and SQS managed encryption SHALL be on by default and SHALL be switchable by `tls_only_policies` and `sqs_managed_encryption`.

#### Scenario: Default
- **WHEN** no flag is passed
- **THEN** the template equals 2.4.0 apart from the subscription dependency

#### Scenario: Waived
- **WHEN** both flags are false
- **THEN** no topic policy, no dead letter queue policy and no `SqsManagedSseEnabled` exist
