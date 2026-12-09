# dynamodb-tables Specification

## Purpose

Build DynamoDB tables from explicit specs with the house defaults, preservable logical IDs, enforced index limits and a persistence mode fixed after the first deploy.

## Requirements

### Requirement: Tables are built from explicit specs
`MultiTable` and `SingleTable` SHALL build tables only from the specs they are given and SHALL NOT import models.

#### Scenario: Irregular feature name
- **WHEN** a spec names a feature whose plural is irregular
- **THEN** its table is created with the declared name

### Requirement: Logical IDs are preservable
A table SHALL keep the logical ID it had when created under the same scope and construct id, and SHALL accept a pinned
logical ID.

#### Scenario: Same scope and id
- **WHEN** a table is created under the scope and id an earlier version of the consumer used
- **THEN** the synthesised logical ID equals the earlier one

#### Scenario: Not a wrapper construct
- **WHEN** a table is created
- **THEN** the construct tree has no construct between the caller's scope and the table, and the table is a
  `dynamodb.Table`

#### Scenario: Pinned
- **WHEN** a spec carries a logical ID
- **THEN** the template uses it

### Requirement: House defaults
Outside LOCAL and DEV a table SHALL use on demand billing, point in time recovery and the RETAIN removal policy; in
LOCAL and DEV it SHALL be destroyable.

#### Scenario: Production table
- **WHEN** the environment is PROD
- **THEN** the table has point in time recovery and `DeletionPolicy` Retain

### Requirement: Index limits are enforced and explained
The library SHALL raise at synth when a table has more than 20 GSIs, when a synth adds or removes more than one GSI on a
table relative to the manifest, and when one slot has two definitions in a single table. Each message SHALL state the
limit, why it exists and what to do.

#### Scenario: More than 20
- **WHEN** a table has 21 GSIs
- **THEN** synth raises naming the table, the count, the quota and how to raise it

#### Scenario: Two indexes added at once
- **WHEN** the manifest lists indexes A and B and the specs add C and D
- **THEN** synth raises, names C and D, and says to deploy them one per update

#### Scenario: Slot conflict
- **WHEN** two specs declare GSI7 with different projections in a single table
- **THEN** synth raises naming both specs

### Requirement: The persistence mode is fixed after the first deploy
The library SHALL raise at synth when the manifest records a mode different from the one requested.

#### Scenario: Specs and manifest edited together
- **WHEN** a branch adds an index to the specs and the same index to its own copy of the manifest
- **THEN** the check against the base manifest still reports the added index

#### Scenario: Switch attempt
- **WHEN** the manifest says `multi` and the consumer requests `single`
- **THEN** synth raises and states that a mode change is a data migration the library does not perform

### Requirement: The schema contract is structural
The components SHALL accept any object providing `get_partition_key`, `get_sort_key` and `get_all_gsis`.

#### Scenario: ltzvf schema
- **WHEN** `ltzvf_cross_platform.persistence.schema.TableSchema` is passed
- **THEN** its keys and registered GSIs, including a consumer registered GSI7, appear in the table
