# CQRS functions

`CqrsFunctions` builds one command function and one query function for every feature that declares them, with
`LambdaPug`. It injects the environment and the declared table access and then calls your hook once per function. It
holds nothing that belongs to one product: names, accounts, secrets and their grants are yours, attached in the hook.

## Example

```python
from aws_cdk import App, Environment, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_dynamodb as dynamodb

from cdk_auto_platform.modules.custom_lambda.infrastructure import LambdaConfig, LambdaPlatform
from cdk_auto_platform.packages.cqrs_functions.declarations import (
    FeatureDeclaration,
    FunctionDeclaration,
    TableAccess,
)
from cdk_auto_platform.packages.cqrs_functions.feature_site import FeatureKind
from cdk_auto_platform.packages.cqrs_functions.functions import CqrsFunctions

stack = Stack(App(), "Compute", env=Environment(account="111111111111", region="eu-west-1"))
orders = dynamodb.Table.from_table_name(stack, "Orders", "orders")


def grant_queue(site, function):
    """The hook: one function at a time, so a grant cannot land on the wrong one."""
    if site.kind is FeatureKind.COMMAND and site.feature == "invoices":
        function.add_to_role_policy(
            iam.PolicyStatement(actions=["sqs:SendMessage"], resources=["arn:aws:sqs:eu-west-1:111111111111:outbox"])
        )


functions = CqrsFunctions(
    stack,
    tenant,  # a TenantBase
    [
        FeatureDeclaration(
            domain="billing",
            feature="invoices",
            command=FunctionDeclaration(tables=(TableAccess(orders, write=True, env_name="ORDERS_TABLE"),)),
            query=FunctionDeclaration(tables=(TableAccess(orders, env_name="ORDERS_TABLE"),)),
        ),
        FeatureDeclaration(domain="billing", feature="reports", query=FunctionDeclaration()),
    ],
    source_for=lambda site: f"src/{site.domain}/{site.feature}/{site.kind.suffix}",
    platform=LambdaPlatform.CODE,
    command_config=LambdaConfig(memory_size_mb=512, timeout_seconds=30),
    query_config=LambdaConfig(memory_size_mb=256, timeout_seconds=15),
    base_environment={"STAGE": "dev"},
    hook=grant_queue,
)
```

This creates three functions (`billing-invoices-commands`, `billing-invoices-queries`, `billing-reports-queries`).
`functions.commands` and `functions.queries` map `<domain>_<feature>` to the function, and `functions.functions` lists
all of them, which is what `LambdaObservability` takes.

## Parameters

| Parameter | Meaning |
| --- | --- |
| `features` | `FeatureDeclaration` list. A function that is `None` is not created. At least one feature. |
| `source_for(site)` | The code directory (`CODE`) or the directory of the `Dockerfile` (`DOCKER`). Required: the library knows no product layout. |
| `platform`, `architecture`, `tracing` | Passed to `LambdaPug`. Tracing is `ACTIVE` by default, as in the pug. |
| `command_config`, `query_config` | `LambdaConfig` per kind (memory, ephemeral storage, timeout). Required, no defaults. A declaration can override memory and timeout for one function. |
| `base_environment`, `environment_for(site)` | Variables for every function, then per site. The declaration's own `environment` wins over both. |
| `exclude_for(site)` | Asset exclusions per site. Use `lambda_context_exclusions` for a Docker image built from the repository root. |
| `name_for(site)` | The name after the tenant prefix. Default `<domain>-<feature>-commands` or `-queries`. |
| `logical_ids` | `{"<domain>/<feature>/<command or query>": "LogicalId"}`. See the next section. |
| `hook(site, function)` | Called once per function after the table grants. |

## The hook contract

- Called exactly once for each function, in build order, with the `FeatureSite` (domain, feature, kind) and that one
  function. An exception from the hook stops the build and propagates.
- Called after the function exists, its declared table access is granted and its logical id is set, so it can add
  statements, event sources or alarms.
- The package attaches nothing else: logs and, while tracing is on, trace writes come from `LambdaPug`; table access
  is exactly what the declaration lists. A query that declares write access raises.
- Product helpers (a secret read, a stream put, a parameter read) stay plain functions in your repository and are
  called from the hook. `tests/cqrs_functions/test_cqrs_functions.py` shows three of that shape producing the same
  policy statements as attaching them directly.
- Read secrets at runtime by name and grant the read in the hook. Never put a secret value in an environment variable:
  environment values are readable with `lambda:GetFunctionConfiguration`.

## Keeping logical ids

The functions are created directly under the scope you pass, with the pug's construct id, so adopting the package does
not move a construct path and the function, role and policy ids stay as they are when the old code used the same scope
and names. If the old ids came from another path, pass `logical_ids` to pin the function ids; the role and policy ids
follow the construct path, so build under the same scope as before. Run `cdk diff` against the deployed stack: the
adoption is correct when it shows no replacement.

Duplicate features, two sites that resolve to one function name or one logical id, an unknown key in `logical_ids` and
a function name over 64 characters all raise at synth, before anything is added to the scope.

## Limits and cost

- Each function adds a role and, with tracing on, an X-Ray write statement. `LambdaObservability` adds three alarms per
  function.
- Concurrency: set `reserved_concurrency` in a declaration to bound one function. Reserved concurrency is taken from
  the account pool, so reserving it on every function can starve the others; leave it unset where a bound is not needed.
- `write=True` grants the CDK read-write set, which includes `DeleteItem`. A command that must never delete needs a
  narrower statement from the hook instead.

## Verifying the grants

The owner runs these; replace the account, region, role and table. Each lists allowed actions and one denied.

```bash
ROLE=arn:aws:iam::111111111111:role/<function-role-name>
TABLE=arn:aws:dynamodb:eu-west-1:111111111111:table/orders

# a query: reads are allowed, a write is implicitly denied
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names dynamodb:GetItem dynamodb:Query dynamodb:PutItem \
  --resource-arns "$TABLE" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table

# a command: reads and writes are allowed, a table that was not declared is denied
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names dynamodb:GetItem dynamodb:PutItem \
  --resource-arns "$TABLE" arn:aws:dynamodb:eu-west-1:111111111111:table/other \
  --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
```

Expected: `GetItem` and `Query` `allowed` on the declared table for both kinds; `PutItem` `implicitDeny` for a query;
every action `implicitDeny` on the table that was not declared. Grants the hook adds need their own commands.
