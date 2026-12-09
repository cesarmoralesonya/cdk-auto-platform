# DynamoDB table components

`cdk_auto_platform.packages.dynamodb_tables` builds tables from explicit specs. It never imports models and never
calls AWS.

```python
from cdk_auto_platform.packages.dynamodb_tables.table_spec import GsiSpec, TableSpec
from cdk_auto_platform.packages.dynamodb_tables.tables import MultiTable, SingleTable

users = TableSpec(
    name_parts=("acme", "demo", "users"),
    partition_key="pk",
    sort_key="sk",
    gsis=(GsiSpec("GSI1", "gsi1pk", "gsi1sk"),),
    ttl_attribute="expires_at",
    construct_id="UsersTable",   # the id your stack already uses
)
tables = MultiTable(self, [users], environment=AppEnvironment.PROD)
```

A schema object that provides `get_partition_key()`, `get_sort_key()` and `get_all_gsis()` (the ltzvf
`TableSchema` does) becomes a spec with `TableSpec.from_schema(name_parts, schema)`. Key attributes are strings.

## House defaults

| Setting | LOCAL, DEV | UAT, PROD |
|---|---|---|
| Billing | on demand | on demand |
| Point in time recovery | off | on |
| Removal policy | destroy | retain |

## Logical IDs

`DynamoTable` subclasses `dynamodb.Table` and is created directly under the scope you pass, with the construct id you
give (`TableSpec.construct_id`, default the table name). CloudFormation derives the logical ID from the construct
path, so a wrapper construct would make it replace every table. Keep the scope and id your stack used before, or pin
the ID with `logical_id=`.

## Index limits

| Limit | Why it exists | What to do |
|---|---|---|
| At most 20 GSIs per table | DynamoDB default account quota | Drop unused indexes, split the table, or ask AWS Support to raise the quota first |
| One GSI created or deleted per stack update | CloudFormation limit: a larger change fails mid deploy | Ship indexes one per deploy, in successive pull requests |
| One definition per slot in `SingleTable` | A slot (`GSI7`) is one index on one table | Move one definition to a free slot |

Synth raises with these explanations. The first and third need no manifest; the second compares with the manifest.

## Persistence mode and the manifest

`MultiTable` creates one table per spec; `SingleTable` creates one table whose GSIs are the union of the specs'. A
mode change moves every item between tables, so the library refuses it after the first deploy and offers no migration.

The consumer commits `table-manifest.<env>.json`, written with `build_manifest(mode, tables)`, recording what is
**deployed**: mode, table names, GSI names. Then call, at synth:

```python
check_against_manifest(tables, base_manifest, mode)   # tables: the specs, or [merge_specs(...)] for single mode
```

`base_manifest` MUST be the file as it is on the base ref (`git show origin/main:table-manifest.dev.json`), not the
copy on the branch, and `None` when the file does not exist yet (first deploy). Comparing with the branch copy always
passes when specs and manifest are edited together. Update the manifest only in a separate pull request opened after
the dev deploy of the one that changed the tables.

The manifest records intent. Verify it against AWS:

```bash
aws dynamodb describe-table --table-name acme-demo-users \
  --query 'Table.GlobalSecondaryIndexes[].IndexName' --output json
```

## Not covered

Data migration between modes, streams, replicas, autoscaling. Removing a table from the specs is not checked against
the manifest; with RETAIN the table stays in AWS.
