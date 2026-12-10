## ADDED Requirements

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
