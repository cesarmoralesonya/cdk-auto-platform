# stack-references Specification

## Purpose

Let one stack reference a resource in another by a deterministic name or an SSM parameter, never by a
CloudFormation export, so stacks stay independently deployable and changeable.

## Requirements

### Requirement: Names are deterministic and checked
`deterministic_name` SHALL return the same name for the same input and SHALL raise when the result exceeds the service limit or contains a character the service refuses.

#### Scenario: Stable
- **WHEN** the same tenant and parts twice
- **THEN** the same name

#### Scenario: Too long
- **WHEN** parts that exceed the limit passed as a parameter
- **THEN** raises with the limit and the length

### Requirement: The SSM hand off creates no export
Publishing and reading an ARN SHALL use a parameter and SHALL not create a CloudFormation export.

#### Scenario: No export
- **WHEN** a publisher and a reader synthesised
- **THEN** neither template has an `Outputs` export for the value

### Requirement: The invoke grant is scoped
`grant_invoke_account_scoped` SHALL limit the source to the account and region.

#### Scenario: Scope
- **WHEN** the synthesised permission
- **THEN** its source ARN names the account and region and no wildcard account

### Requirement: The authorizer invoke grant matches the authorizer source ARN
`grant_authorizer_invoke_account_scoped` SHALL create a permission whose principal is `apigateway.amazonaws.com`, whose source account is the stack account and whose source ARN is `arn:{partition}:execute-api:{region}:{account}:*/authorizers/*`.

#### Scenario: Matches the documented authorizer ARN
- **WHEN** the synthesised source ARN is matched as a wildcard pattern against `arn:aws:execute-api:eu-west-1:111111111111:a1b2c3d4e5/authorizers/xyz789`
- **THEN** it matches

#### Scenario: Does not match an integration ARN
- **WHEN** the same pattern is matched against `arn:aws:execute-api:eu-west-1:111111111111:a1b2c3d4e5/prod/GET/orders`
- **THEN** it does not match

#### Scenario: Scoped to account and region
- **WHEN** the permission is synthesised
- **THEN** the source ARN names the stack region and account, no wildcard account or region, and `SourceAccount` is the stack account

### Requirement: The integration grant is unchanged
`grant_invoke_account_scoped` SHALL keep its source ARN `*/*/*/*` and its default logical id `ApiGatewayInvoke`.

#### Scenario: Existing output
- **WHEN** only `grant_invoke_account_scoped` is called with defaults
- **THEN** the template holds one permission with source ARN ending `:*/*/*/*` and logical id starting `FnApiGatewayInvoke`

### Requirement: Both grants coexist on one function
The two functions SHALL use different default permission ids.

#### Scenario: Both on one function
- **WHEN** both are called with defaults on the same function
- **THEN** synth succeeds and the template holds two permissions

### Requirement: The authorizer grant fails closed
`grant_authorizer_invoke_account_scoped` SHALL raise when the stack account or region is not concrete.

#### Scenario: Agnostic stack
- **WHEN** called on a stack with no env
- **THEN** raises a ValueError that names the account and region
