# usage-plans Specification

## Purpose

Usage plans that meter and limit a caller another mechanism authenticated, and the narrow grant that lets a runtime role issue API keys. A plan is a fairness tool, never an authenticator on its own. Plans are infrastructure, keys are data created at runtime, and no key value is ever a parameter or part of a template.

## Requirements

### Requirement: A plan needs its numbers
A usage plan SHALL require a stage, a rate and burst throttle and a quota with a period, with no defaults.

#### Scenario: Missing quota
- **WHEN** a plan is built without a quota
- **THEN** construction raises and names the argument

#### Scenario: Complete plan
- **WHEN** a plan is built with all four
- **THEN** it is attached to the stage in the same stack

### Requirement: The template holds no keys
The package SHALL NOT create an API key resource and no template SHALL contain a key value.

#### Scenario: No key resource
- **WHEN** the fixture is synthesised
- **THEN** no `AWS::ApiGateway::ApiKey` exists

#### Scenario: Value check
- **WHEN** the template is scanned for a key value pattern
- **THEN** none is found

### Requirement: A metered group requires a key
Every method of a metered group SHALL require a key, except `OPTIONS`, which stays open.

#### Scenario: Method without a key
- **WHEN** a metered method does not require a key
- **THEN** synth fails and names the method

#### Scenario: Preflight
- **WHEN** the `OPTIONS` method of a metered group
- **THEN** it requires no key and no authorizer

### Requirement: The authorizer key source needs the authorizer
Key source `AUTHORIZER` SHALL be accepted only when the group uses the request authorizer of `add-lambda-authorizer`.

#### Scenario: Wrong pairing
- **WHEN** key source `AUTHORIZER` is used on a Cognito group
- **THEN** construction raises and offers `HEADER`

### Requirement: The key management grant is narrow
`grant_manage_keys` SHALL allow key creation, update and attachment on this API's plans only and SHALL NOT allow deletion of plans or keys of other APIs.

#### Scenario: Grant content
- **WHEN** the grant is applied to a role
- **THEN** its policy lists exactly the allowed actions on this API's plan ARNs

#### Scenario: Denied action
- **WHEN** the owner simulates `DeleteUsagePlan` for the role
- **THEN** the simulation answers denied
