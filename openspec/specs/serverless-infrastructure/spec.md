# serverless-infrastructure Specification

## Purpose

Declare the shape of a serverless tenant: a blueprint with a required persistence mode, validated when the tenant is
built, without breaking serverless tenants that carry no blueprint.

## Requirements

### Requirement: A serverless blueprint declares its persistence mode
`ServerlessBlueprint` SHALL require `persistence_mode` to be `single` or `multi`.

#### Scenario: Missing mode
- **WHEN** a blueprint is built without a mode
- **THEN** construction raises and lists the valid values

#### Scenario: Valid blueprint
- **WHEN** a blueprint is built with `multi` and a list of table specs
- **THEN** the tenant exposes it

### Requirement: Existing serverless tenants keep working
A serverless tenant without a blueprint SHALL remain valid.

#### Scenario: Upgrade
- **WHEN** a consumer on the previous version upgrades without changing its tenant
- **THEN** synth output is unchanged
