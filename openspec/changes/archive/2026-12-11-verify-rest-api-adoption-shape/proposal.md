## Why

`iden-q-tx-platform` step 8 (`adopt-rest-api-and-lambda-authorizer`) is blocked on two library gaps, listed in its
program as "`RestApiPackage` permission collapse (one wildcard `AWS::Lambda::Permission` per function)" and "verify an
empty `IdentitySource` with cache TTL 0 against CloudFormation". This change measured both against the synthesised API
stack of the product (aws-cdk-lib 2.253.0, library 2.7.0, dev and prod, read 2026-12-11) before writing any code. The
measurement does not support the premise of the first gap:

| Figure | Value | Source |
| --- | --- | --- |
| `AWS::Lambda::Permission` in the product API stack, dev and prod | 0 | synth of `ApiGatewayStack`, both environments |
| Resources in that stack | 372 (96 resources, 269 methods, 1 authorizer, 1 RestApi, 1 deployment, 1 stage, 1 role, 1 account, 1 SSM parameter) | same |
| Why there are none | every function is imported with `from_function_attributes(function_arn=<SSM parameter value>, skip_permissions=True)`: an unresolved token ARN, so CDK adds no permission; the invoke grant lives in the compute stack | `server/aws/cdk/references.py` `import_lambda`, compute stack `grant_invoke_account_scoped` |
| Effect of the product `collapse_lambda_permissions` | none: `fn.add_permission` on such a function is a no-op | same synth |
| Library `invoke_permissions="per_function"` | exists since 2.4.0 | `docs/rest-api.md` |
| Library output for the same imported functions, both modes | 0 permissions, templates equal | `tests/rest_api/test_adoption_shape.py` |

So there is no permission to collapse in the shape the product deploys, and the library already renders none for it. The
second gap is also already closed in code: the library expresses an empty identity source with a TTL of 0 and renders
the properties the product deploys. What the measurement did find is a larger set of differences between what
`RestApiPackage` builds and the product's API (resource tree, public trees, CORS, stage settings, logical ids), which
make a zero difference adoption impossible today. They are recorded as findings, not fixed here.

## What Changes

- Tests that pin the measured product shape against the library (`tests/rest_api/test_adoption_shape.py`): functions
  imported from a token ARN get no permission in either mode; the authorizer with no identity source and TTL 0 renders
  `AuthorizerResultTtlInSeconds 0`, `IdentitySource ""`, `Type REQUEST`, equal to a hand built request authorizer.
- Docs: `docs/rest-api.md` and `docs/lambda-authorizer.md` state both facts, with the evidence and its limits.
- `findings.md`: every other difference found, with its measured source, for the owner to schedule.
- No change to `src/`. No new option. No behaviour change by default.

## Capabilities

### New Capabilities
- `rest-api-adoption-shape`: what the library guarantees for an adopter whose functions are imported and whose
  authorizer has no identity source

### Modified Capabilities
None.

## Out of scope

- A new `RestApiPackage` option to collapse permissions. Rejected in the design: nothing deployed needs it.
- Every item in `findings.md` (tree, public trees, CORS, stage settings, logical ids, endpoint type, CloudWatch role,
  authorizer `FailMode` metadata, fail open bound). Each is a library change of its own.
- Version bump and release. Releases happen only on the owner's explicit request.
- Anything in `iden-q-tx-platform`, which was read only.

## Consumer risk

None for any consumer: no source file changes, so no synthesised output changes. Tests and docs only. The risk that
matters is the one in the findings: a consumer who reads the program row "step 8 waits for permission collapse" would
think that closing it makes the adoption possible, and it does not (findings F4 to F9).
