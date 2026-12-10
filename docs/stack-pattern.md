# Serverless stack pattern

A serverless tenant (`InfrastructureTypes.SERVERLESS`) may carry a `ServerlessBlueprint`:

```python
from cdk_auto_platform.models.blueprints.serverless_blueprint import ServerlessBlueprint

TenantBase(..., infrastructure_type=InfrastructureTypes.SERVERLESS,
           serverless_blueprint=ServerlessBlueprint("multi", tables=[users_spec]))
```

`persistence_mode` is required: `single` or `multi`. There is no default, so the choice is never silent. A missing or
unknown value raises and lists the valid ones. The blueprint is optional: a serverless tenant without one keeps working,
and reading `tenant.serverless_blueprint` then raises. Passing a blueprint to a non serverless tenant raises. The
blueprint carries intent only; tables are built by `cdk_auto_platform.packages.dynamodb_tables` (see
`dynamodb-tables.md`).

## Stack layout

- One stack per concern (persistence, compute, API, messaging).
- Stacks depend on each other only to order deployment (`add_dependency`).
- A resource in another stack is referenced by its deterministic name, built from the same name parts.
- No CloudFormation exports: an export blocks changing or deleting the exporting resource while it is imported.

## Deterministic references

`cdk_auto_platform.packages.deterministic_references` carries the three pieces a stack needs to reference another
stack without an export. It knows no product: names, accounts and prefixes are parameters.

```python
from cdk_auto_platform.packages.deterministic_references.grants import (
    grant_authorizer_invoke_account_scoped,
    grant_invoke_account_scoped,
)
from cdk_auto_platform.packages.deterministic_references.names import deterministic_name, ssm_parameter_name
from cdk_auto_platform.packages.deterministic_references.ssm_handoff import SsmArnPublisher, SsmArnReader

name = deterministic_name(("acme", "demo", "dev"), "fn", "orders")           # acme-demo-dev-fn-orders
path = ssm_parameter_name(("acme", "demo", "dev"), "fn-arn", "orders")       # /acme/demo/dev/fn-arn/orders

SsmArnPublisher(compute_stack, "OrdersArn", parameter_name=path, value=fn.function_arn)
arn = SsmArnReader(api_stack, "OrdersArn", parameter_name=path).value
api_stack.add_dependency(compute_stack)

grant_invoke_account_scoped(fn)  # API Gateway may invoke from this account and region, no API id needed
grant_authorizer_invoke_account_scoped(auth_fn)  # same, for a REQUEST authorizer function
```

- `deterministic_name` raises when a part is empty, has a character the service refuses, or the separator is not one allowed character,
  or the name is longer than `max_length` (64 by default, the Lambda limit). Parts that contain the separator can build
  the same name from different inputs (`a-b`,`c` and `a`,`b-c`), which fails at deploy with an already exists error. Pass `prefix` to keep names that are already deployed: adopting the
  helper then never renames a resource.
- Deploy the publishing stack first. A reader deployed before it fails at deploy and the message names the missing
  parameter. Deleting the publisher breaks every reader, so remove readers first.
- `grant_invoke_account_scoped` needs a stack with a concrete account and region and raises otherwise. The permission
  is limited to `apigateway.amazonaws.com`, but within this account and region it admits EVERY API Gateway API, any
  stage, method and path, including an API with no authorizer added later. Use it only where every API of the account
  is trusted to reach that function; the alternative is a per API grant, which needs the API id and so a dependency.
- `grant_authorizer_invoke_account_scoped` is the same grant for a REQUEST authorizer function. API Gateway invokes
  an authorizer with the source ARN `arn:aws:execute-api:<region>:<account>:<api id>/authorizers/<authorizer id>`
  (two slashes), which the `*/*/*/*` of `grant_invoke_account_scoped` does NOT match: applying that grant to an
  authorizer makes every protected route answer 500. The authorizer grant uses `<region>:<account>:*/authorizers/*`
  and sets `SourceAccount`. Its default permission id is `ApiGatewayAuthorizerInvoke`, so a function can hold both
  grants. It admits every authorizer of the account and region, with the same trust caveat as above. `*` crosses slashes in
  ArnLike, so `*/authorizers/*` also matches an integration ARN like `a1/prod/GET/authorizers/x` if the same function is
  also an integration target on a path containing `authorizers`. The template
  is tested against the documented ARN format only; acceptance by a real API Gateway needs a deploy and is not
  verified by the tests. A product that keeps a local authorizer grant under another logical id can migrate by
  passing that id as `permission_id` to keep the resource name.
- A writer with `ssm:PutParameter` on the path can redirect an invoke target: scope that permission to the path.
