## Why

`InfrastructureTypes.SERVERLESS` exists, but only to skip VPC validation in `TenantBase`. There are blueprints for ECS
Fargate and RDS and none for serverless, so each serverless product assembles its own stacks. The new type is a
declared, validated shape: serverless compute plus a persistence mode, single or multi table.

## What Changes

- `ServerlessBlueprint` with `persistence_mode` (`single` or `multi`, required) and the table specs.
- `TenantBase` validates that a serverless tenant carries a blueprint with a mode, and raises with the reason otherwise.
- A documented stack pattern: stacks per concern with ordering dependencies only, resources referenced by deterministic
  name, no CloudFormation exports; the pattern iden-q uses today.

## Out of scope

- Generating the Lambda, API Gateway or messaging stacks. Those stay product code until a second product needs the
  same shape.
- Changing ECS or RDS blueprints.

## Consumer risk

`TenantBase` gets a stricter check for serverless tenants. Contained by making it opt in: today no consumer
passes a serverless blueprint, and an absent one stays valid until the consumer opts in.
