## Context

Evidence, all measured on 2026-12-11 with aws-cdk-lib 2.253.0 and `cdk-auto-platform` 2.7.0 installed from PyPI in a
fresh virtualenv, by importing the product's `ApiGatewayStack` read only and calling `app.synth()` for the dev and the
prod tenant (the product's own `IdenQTenantTxPlatform`). The two templates have the same shape (372 resources each).
Nothing was deployed and no AWS account was reached, so everything about what CloudFormation or API Gateway accepts rests
on documentation or on the product having deployed the shape, as said where it matters.

| Figure | Value | Source |
| --- | --- | --- |
| Lambda permissions in the API stack | 0, dev and prod | synth |
| Methods | 269: 155 `CUSTOM` with the authorizer, 114 `NONE` | synth |
| Integrations | `AWS_PROXY` POST 64, GET 42, PUT 30, PATCH 30, DELETE 30, OPTIONS 20; `MOCK` OPTIONS 53 | synth |
| Authorizer properties | `AuthorizerResultTtlInSeconds 0`, `IdentitySource ""`, `Type REQUEST`, `Name` a literal, no `AuthorizerCredentials` | synth |
| Stage | name `api`, `TracingEnabled true`, method settings `/*` `*` with `LoggingLevel` (ERROR in prod), `DataTraceEnabled false`, `MetricsEnabled true`, throttle 5000 rate and 8000 burst, plus 8 route overrides of 20 rate and 40 burst | synth |
| RestApi | `EndpointConfiguration REGIONAL`, a description, an `AWS::ApiGateway::Account` with its CloudWatch role | synth |
| Library output for functions with token ARNs | 0 permissions in `per_route` and in `per_function`, equal templates | `tests/rest_api/test_adoption_shape.py` |
| Library output for a function with a literal same account ARN serving both sides of one feature | 4 permissions in `per_route`, 1 in `per_function` | `tests/rest_api/test_rest_api.py` (`test_a_same_account_imported_function_is_granted_in_both_modes`), and the mutation run in the Log |

## Decisions

### 1. No `RestApiPackage` option to collapse permissions
The product's `collapse_lambda_permissions` was written for functions that sat in the API stack, where `LambdaIntegration`
adds two permissions per method. Today every function is imported from an SSM parameter, so the API stack has none and the
method is a no-op. The library already offers `invoke_permissions="per_function"` (2.4.0) for the other case, and both
modes render nothing for a function the integration cannot grant. Adding a second collapse option would have no consumer
and a published option is forever.
Rejected: an option that reproduces `ApiInvoke-<key>` ids under each function ("same logical ids as the product"). Those
ids exist only if the product builds functions in the API stack, which it no longer does; a library option written for
that case would carry a logical id scheme nothing deploys.
Rejected: waiting for the owner before measuring. The brief asked to measure and pin literals first, and the measurement
is what shows the option is unneeded.

### 2. The authorizer needs no library change
`CustomAuthorizerSpec(cache_ttl_seconds=0, fail_mode=..., identity_sources=())` is accepted and renders the product's
properties, equal to a hand built `RequestAuthorizer(identity_sources=[], results_cache_ttl=Duration.seconds(0))` once the
RestApi reference is removed. The key `IdentitySource` is present with the empty string, not absent: that is what CDK
writes for an empty list, for the product and for the library alike. The remaining differences are recorded as findings
(F2, F3) because each is a decision, not a defect: the `FailMode` metadata is the library's record of the fail mode and the
`Authorizer` construct id is part of its path.

### 3. CloudFormation acceptance of an empty `IdentitySource` with TTL 0
Evidence, in order of weight:
1. The CloudFormation reference for `AWS::ApiGateway::Authorizer`, read 2026-12-11: `IdentitySource` "for the REQUEST
   authorizer, this is required when authorization caching is enabled", and `AuthorizerResultTtlInSeconds` "if it equals 0,
   authorization caching is disabled". With caching off the property is not required.
2. The product deploys exactly this resource (its source says the authorizer replaced a TOKEN one under the same logical
   id), so dev and prod accept it. Not re-observed here: no account was available.
3. The library refuses the opposite combination (TTL above 0 with no source) at construction, with a test.
Residual: no `aws cloudformation validate-template` or change set was run. The product's `deploy-dev` after adoption is the
check, and its task 1.3 stays with the owner of that repository.

### 4. Findings are written, not fixed
Anything beyond the two items goes to `findings.md` (brief rule: do not silently widen scope). Rejected: starting the
resource tree work here. It is the largest item (F4) and needs its own design.

### 5. Tests are characterisation tests, proved by mutation
The tests pass on the unchanged source because the behaviour already exists. To show they are not vacuous, the token ARN
was replaced by a literal same account ARN: the permission tests then fail with the permissions that appear (recorded in the
Log). They sit beside the existing rest-api tests and use no product string except as a neutral literal.

## Edge cases

- A function imported with a literal ARN in the stack's account gets permissions in both modes. The product never does this
  for its API stack, so the pinned shape is only the token ARN one. A later change of how the product imports functions
  moves it out of the pinned shape and is visible as a permission diff.
- An authorizer function imported the same way gets no `Permissions` resource from the library either; the product grants
  that in its own code, outside the library.

## Log

- 2026-12-11: baseline suite on aws-cdk-lib 2.253.0: 1342 passed before any edit.
- 2026-12-11: mutation run: with `_imported` returning a literal same account ARN, 5 of the first 10 tests fail (the
  function permission test and the authorizer permission test, each in both modes, and the equality of the two modes) and
  the 5 authorizer property tests still pass. The reviewer then asked for the contrast to be a test: 4 tests were added (a token ARN with `skip_permissions` false gives 0 in both modes; literal ARNs give 7 permissions in `per_route` and 4 in `per_function` for the fixture), 14 in all.
- 2026-12-11: the brief expected `IdentitySource` to be absent; both sides emit `""`.
