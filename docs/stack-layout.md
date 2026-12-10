# Serverless stack layout

A serverless platform is split into one stack per concern, so each stack deploys on its own and a diff stays small.
The library gives the base class of each concern and a builder that creates the requested ones in a fixed order.
The base classes create no resource: a product subclasses one and adds what it needs.

| Concern | Base class | Module |
| --- | --- | --- |
| `persistence` | `PersistenceStack` | `stacks/serverless/persistence_stack/component.py` |
| `messaging` | `MessagingStack` | `stacks/serverless/messaging_stack/component.py` |
| `compute` | `ComputeStack` | `stacks/serverless/compute_stack/component.py` |
| `api` | `ApiStack` | `stacks/serverless/api_stack/component.py` |
| `observability` | `ObservabilityStack` | `stacks/serverless/observability_stack/component.py` |

## Building

```python
from cdk_auto_platform.stacks.serverless.serverless_stacks import ServerlessStacks

stacks = ServerlessStacks.build(
    app, tenant, ["persistence", "messaging", "compute", "api"],
    stack_ids={"persistence": "LegacyDatabase"},          # keep an id that is already deployed
    stack_types={"compute": MyComputeStack},              # a subclass of ComputeStack that adds resources
)
```

- Only the requested concerns are created. An unknown name raises and lists the five valid ones. The order of the
  request does not matter.
- The default stack id is the deterministic name `<company>-<product>-<environment>-<concern>`. Pass `stack_ids` to
  keep ids already deployed: CloudFormation treats a renamed stack as a new one.
- Every stack gets the tags of `TagRulesBuilder` (company, product, environment) and the account and region of the
  tenant when it has them.

## Order

Declared with `add_dependency`, only for the concerns that were requested:

1. `persistence` and `messaging` have no prerequisite.
2. `compute` is deployed after `persistence` and `messaging`.
3. `api` is deployed after `compute`. Requesting `api` without `compute` raises and names `compute`.
4. `observability` is independent.

`cdk list` prints the stacks in this order. A cycle added by a consumer is refused by CDK when the edge is added.

## No exports

A stack of the layout declares no CloudFormation export: an export blocks changing or deleting the exporting
resource while it is imported. `export_value` raises, an Output with an export name fails synth, and a stack
references another by deterministic name (see `stack-pattern.md`, `SsmArnPublisher`, `SsmArnReader`). A direct
reference to a resource of another stack makes CDK create an export on its own, so hand values over by name.

## Where a stack lives

A class deriving from a `*Stack` base lives in `stacks/<kind>/<concern>_stack/component.py`. The test
`tests/stacks/test_serverless_stack_layout.py` walks the source tree and fails naming any file that holds one elsewhere.
It matches the base class name, so a stack that inherits through an alias without `Stack` in its name is not seen.

## Not covered

The existing ECS stacks (`core_stack`, `shared_stack`) keep working and are not re-laid out. The `cicd` and `ci_runner`
stacks are hand deployed and stay outside the builder.
