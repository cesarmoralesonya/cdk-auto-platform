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
from cdk_auto_platform.packages.deterministic_references.grants import grant_invoke_account_scoped
from cdk_auto_platform.packages.deterministic_references.names import deterministic_name, ssm_parameter_name
from cdk_auto_platform.packages.deterministic_references.ssm_handoff import SsmArnPublisher, SsmArnReader

name = deterministic_name(("acme", "demo", "dev"), "fn", "orders")           # acme-demo-dev-fn-orders
path = ssm_parameter_name(("acme", "demo", "dev"), "fn-arn", "orders")       # /acme/demo/dev/fn-arn/orders

SsmArnPublisher(compute_stack, "OrdersArn", parameter_name=path, value=fn.function_arn)
arn = SsmArnReader(api_stack, "OrdersArn", parameter_name=path).value
api_stack.add_dependency(compute_stack)

grant_invoke_account_scoped(fn)  # API Gateway may invoke from this account and region, no API id needed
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
- A writer with `ssm:PutParameter` on the path can redirect an invoke target: scope that permission to the path.
