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
