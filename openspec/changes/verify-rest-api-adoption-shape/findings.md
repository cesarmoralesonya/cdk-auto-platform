## Findings

Every difference found between what the library builds and the product API (measured on the synthesised dev and prod
`ApiGatewayStack`, aws-cdk-lib 2.253.0, library 2.7.0, read 2026-12-11), beyond the two items of the brief. None is fixed
in this change. "Blocks zero diff" means the product's `Infra Diff` gate (it compares whole templates, `Metadata`
included) cannot be empty after adopting `RestApiPackage` until it is closed.

| # | Finding | Product (measured) | Library | Blocks zero diff |
| --- | --- | --- | --- | --- |
| F1 | Permission collapse premise | The API stack holds 0 `AWS::Lambda::Permission`: functions are imported from an SSM value, so `collapse_lambda_permissions` is a no-op and the invoke grants live in the compute stack | `invoke_permissions="per_function"` exists since 2.4.0 and renders 0 permissions for such functions, in both modes (pinned by a test) | No. No library change is needed. If the product ever builds functions in the API stack: product id `<function path>ApiInvoke<key>` (for example `FApiInvokecmdxE3C2830B`), library id `<package id>InvokeFrom<function unique id>`; properties equal (`lambda:InvokeFunction`, `apigateway.amazonaws.com`, source ARN `<api id>/*/*/*`), ids differ |
| F2 | Authorizer metadata and path | Authorizer resource has no `Metadata`; construct id `jwt-token-authorizer` | The pug writes `Metadata.FailMode` on the resource and builds it under the id `Authorizer`, so `aws:cdk:path` differs when path metadata is on; `name` and `logical_id` must be passed to keep the deployed ones | Yes, by the `FailMode` metadata and the path. A library option to omit the record or keep the path is a decision for the owner (the record is the fail mode declaration of the library) |
| F3 | Fail mode | The authorizer function fails open only when the revocation read of a machine token hits a DynamoDB availability error, in the handler; no time bound is written | `fail_mode="open"` requires an `open_reason` and a positive `open_bound_seconds`; `closed` would record a false statement for this product | Owner decision: state a bound (a number of seconds) or accept a documented reason with the bound the owner chooses. Not a library defect |
| F4 | Resource tree | `/v1/<domain>/<feature>` (domain and feature may differ from the internal names through a public path map), methods on the feature resource itself and on `{proxy+}` (POST, PUT, PATCH, DELETE for commands; GET for queries), 96 resources and 269 methods | `enrol_feature` builds only `/<feature>/commands/{proxy+}` POST and `/<feature>/queries/{proxy+}` GET; a feature name is one path segment (no `/`, so no `v1/iam/auth`) | Yes. The largest gap: no root prefix, no two level path, no extra verbs, no methods on the feature resource |
| F5 | Public trees | 114 `NONE` methods (73 of them preflights, 41 public routes), each a hand built resource with its own preflight (public auth routes, cryptography routes, wallet routes, plans, coupons, referral validation) | `public_routes` only declares a decision for a route; it creates no resource | Yes |
| F6 | CORS preflight | 53 `MOCK` `OPTIONS` plus 20 `OPTIONS` answered by the Lambda (credentialed cookie CORS); no gateway responses | No preflight at all; six `AWS::ApiGateway::GatewayResponse` resources are always added and cannot be switched off | Yes, both ways: missing methods and six extra resources |
| F7 | Stage settings | `TracingEnabled true` outside local, method settings `/*` with `LoggingLevel` per environment, `DataTraceEnabled false`, `MetricsEnabled true`, throttle 5000 and 8000, and 8 route overrides (20 and 40) on public leaf routes | `StageOptions` sets the stage name and the throttle only: no logging level, data trace, metrics or tracing; `route_throttles` accepts only enrolled proxy routes (anything else fails synth as never enrolled) | Yes |
| F8 | RestApi properties | `Description`, `EndpointConfiguration` REGIONAL, `cloud_watch_role` true (an `AWS::IAM::Role` and an `AWS::ApiGateway::Account`) | No description or endpoint type argument (CDK default is EDGE); `cloud_watch_role=False` is fixed by design (the account role is the account owner's) | Yes |
| F9 | Logical ids | Ids derive from the construct path under `<company>-<product>-api-gateway-<env>` (for example the RestApi `idenqtxplatformapigatewayprod7894BA82`) for the RestApi, 96 resources, 269 methods, the deployment, the stage, the role and the account | Overrides exist for the RestApi, the stage and the authorizer only; every other id derives from `Rest/Api/...` and would differ, so CloudFormation would replace each resource and method | Yes, and the most dangerous: replacing 365 resources and methods of the API in front of every request. It needs a construct path or id preservation option like `SplitKeyConstructPath` |
| F10 | Outputs and SSM | The `Endpoint` output and an `ApiExecuteUrl` output, one SSM parameter | The `Endpoint` output is created by CDK with an id derived from the path; the parameter and `ApiExecuteUrl` stay product side | Yes for the `Endpoint` output id, through F9 |

## How every figure was produced

The product repository is `iden-q/iden-q-tx-platform` (read only, shallow clone at the main head of 2026-12-11), not this
one. Every figure below comes from the template `iden-q-tx-platform-api-<env>.template.json`, written by this command from
the product root, with a virtualenv holding `aws-cdk-lib==2.253.0`, `cdk-auto-platform==2.7.0` and the product's
`ltzvf-cross-platform==0.4.0`:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python synth_api.py <dev|prod> <outdir>
# synth_api.py: tenant = IdenQTenantTxPlatform().dev() or .prod(); app = App(outdir=<outdir>);
#   ApiGatewayStack(app, tenant, env=Environment(account=tenant.AWS_ACCOUNT, region=tenant.AWS_REGION)); app.synth()
```

The counts are a count of `Resources[*].Type` and of `Method` properties (`AuthorizationType`, `Integration.Type`,
`HttpMethod`) in that file; the stage, RestApi and authorizer figures are the `Properties` of the matching resources. The
source of each finding in the product repository:

| Finding | Product file read |
| --- | --- |
| F1 | `server/aws/cdk/references.py` (`import_lambda`), `server/aws/cdk/stacks/api_gateway_stack/infrastructure.py`, `server/aws/cdk/stacks/compute_stack/infrastructure.py`; template resource type count of `AWS::Lambda::Permission` |
| F2, F3 | `server/aws/cdk/stacks/tx_platform_stack/api_gateway/infrastructure.py` (`configure_authorizer`), `src/platform/authorizer/handler.py`; template `AWS::ApiGateway::Authorizer` |
| F4, F5, F6 | `server/aws/cdk/stacks/tx_platform_stack/api_gateway/infrastructure.py` (`_create_api_resources`, `_enroll_*`, `_add_public_*`, `_add_cors_options_method`, `_add_lambda_cors_options_method`); template counts of `AWS::ApiGateway::Resource` (96) and `AWS::ApiGateway::Method` (269, `NONE` 114 of which `OPTIONS` 73) |
| F7, F8 | same file (`_create_rest_api`); template `AWS::ApiGateway::Stage` `MethodSettings`, `TracingEnabled`, `AWS::ApiGateway::RestApi` and `AWS::ApiGateway::Account` |
| F9, F10 | template logical ids and `Outputs`; library side `src/cdk_auto_platform/packages/rest_api/rest_api.py` (`_apply_logical_ids`, `_create_api`) |

Library side of every "Library" cell: `src/cdk_auto_platform/packages/rest_api/{rest_api,settings,gateway_responses}.py` and
`src/cdk_auto_platform/modules/lambda_authorizer/infrastructure.py`, plus a fixture built in this session with the same
functions and read from `Template.from_stack(...)` (the behaviour for the authorizer and the permissions is the pinned
tests; the other library cells are read from the source files above, not from a synthesised comparison).

## Corrections to the brief

- `IdentitySource` is not absent: both CDK and the library write the empty string.
- The deployed API stack has no permission to reproduce (F1).

## What would unblock step 8, in order

1. F4, F5, F6, F7, F8 and F9 are library work of the size of a new package capability; none of them is permission collapse.
2. F2 and F3 are owner decisions with a small library cost.
3. The program rows for step 8 should say so, instead of "permission collapse missing".
