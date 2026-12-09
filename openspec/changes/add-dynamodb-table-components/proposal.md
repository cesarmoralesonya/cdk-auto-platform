## Why

Two products carry the same DynamoDB construct, copied: iden-q creates one table per domain feature (14 tables, 23 GSIs
today), xtellaris creates one table with 6 GSIs. Both translate GSI definitions to CDK by hand, both discover or
declare tables differently, and neither tells the next developer about the limits CloudFormation puts on indexes.

## What Changes

- `TableSpec`: name parts, key attribute names, GSIs, TTL attribute, optional pinned logical ID.
- `TableSchemaLike`: a structural Protocol (`get_partition_key`, `get_sort_key`, `get_all_gsis`). The ltzvf
  `TableSchema` satisfies it, so the library reads that contract without depending on `ltzvf-cross-platform`.
- `DynamoTable`: one construct that applies the house defaults (on demand billing, point in time recovery outside
  LOCAL and DEV, RETAIN outside LOCAL and DEV, TTL, GSI projection).
- `MultiTable`: one table per spec. `SingleTable`: one table whose GSIs are the union of the specs' GSIs, refusing a
  slot declared with two different definitions.
- Index limits enforced at synth and explained in the error text and in `docs/dynamodb-tables.md`.
- Mode lock: a manifest records the mode and table names; changing mode after the first deploy raises.

## Out of scope

- Migrating data between modes. A mode change is a data migration and is not offered.
- Streams, replicas, contributor insights, autoscaling.
- The serverless blueprint (`add-serverless-blueprint`).

## Consumer risk

A construct that changes a logical ID makes CloudFormation replace the table. Contained by explicit `logical_id`
pinning, tests that synthesise a consumer-shaped stack and compare logical IDs, and consumer-side zero diff gates.
