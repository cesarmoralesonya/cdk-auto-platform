## ADDED Requirements

### Requirement: The default invoke permissions are unchanged
`RestApiPackage` SHALL, when `invoke_permissions` is absent or `"per_route"`, render the same `AWS::Lambda::Permission` resources, with the same logical ids and properties, as the version before this change.

#### Scenario: The default template is pinned
- **WHEN** two features, each with one function serving both sides, are enrolled with no `invoke_permissions`
- **THEN** the template has eight permission resources, two per route, whose logical ids and properties equal those recorded in the test

#### Scenario: Explicit per route equals the default
- **WHEN** the same enrolment is synthesised with `invoke_permissions="per_route"`
- **THEN** the whole template equals the one synthesised without the argument

### Requirement: One permission per function on request
`RestApiPackage` SHALL, when `invoke_permissions="per_function"`, render exactly one `AWS::Lambda::Permission` for each distinct function, scoped to this API id, and none per route.

#### Scenario: A function serving both sides and several features
- **WHEN** one function is enrolled for both sides of two features
- **THEN** the template has one permission for that function, with `Action` `lambda:InvokeFunction`, `Principal` `apigateway.amazonaws.com` and a source ARN ending in this API's id followed by `/*/*/*`

#### Scenario: Distinct functions each get one
- **WHEN** two features use two different functions
- **THEN** the template has two permissions, each naming its own function

#### Scenario: Nothing else changes
- **WHEN** the same enrolment is synthesised in both modes
- **THEN** every resource that is not an `AWS::Lambda::Permission` has an identical logical id and identical properties in the two templates

#### Scenario: The grant stays on this API
- **WHEN** the permission source ARN is read
- **THEN** it names this API's id and the package's own account and region, and no wildcard stands in place of the API id, the account or the region

### Requirement: The mode is validated
`RestApiPackage` SHALL raise at construction when `invoke_permissions` is anything other than `"per_route"` or `"per_function"`.

#### Scenario: A typo is refused
- **WHEN** `invoke_permissions="per-function"` is passed
- **THEN** construction raises a `ValueError` that names the argument and both accepted values

### Requirement: A function the integration cannot grant gets no statement
`RestApiPackage` SHALL add no permission for a function that cannot take resource policy statements, in either mode.

#### Scenario: An imported function
- **WHEN** an imported function (`Function.from_function_arn` without a same account stack) is enrolled in either mode
- **THEN** the template has no permission for it
