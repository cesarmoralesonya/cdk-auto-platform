## Decisions

- **Explicit specs, no discovery.** The component never imports a model by module path. Rejected: the `importlib` and
  `rstrip("s")` convention both products grew, which fails silently on the first irregular name.
- **Structural Protocol for the schema.** Rejected: a hard dependency on `ltzvf-cross-platform`, which would pull the
  runtime library and its version into every CDK consumer. An optional extra was also rejected, since a Protocol needs
  none.
- **`DynamoTable` is a subclass of `dynamodb.Table`, and `MultiTable` and `SingleTable` are functions that create
  tables, not constructs.** A wrapper construct adds a path segment, the logical ID is built from the path, and
  CloudFormation would replace every table. Each table is created under the caller's scope with the caller's construct
  id. `logical_id=` pins one explicitly when a path cannot be kept.
- **Index limits are enforced where they bite and explained where they are read.**
  - At most 20 GSIs per table, the default account quota. The component raises above 20 and says the quota can be
    raised only through AWS Support.
  - CloudFormation creates or deletes one GSI per stack update. Against the manifest, a synth that adds or removes more
    than one GSI on a table raises, lists the indexes, and says to ship them in successive deploys.
  - In `SingleTable` the same slot name with two projections is a conflict, as `register_gsi` already treats it.
  The wording of each error and the docs page are acceptance criteria, not polish.
- **Mode lock by manifest, read from the base ref.** The consumer commits `table-manifest.<env>.json` (mode, table
  names, GSI names) and it records what is DEPLOYED. Synth compares the specs with the manifest as it is on
  `origin/main`, never with the copy on the branch. A pull request that edits both specs and manifest is therefore
  still checked against the last merged state. The manifest changes only in a separate pull request opened after the
  dev deploy of the one that changed the tables. Rejected: updating it in the same pull request, which makes the
  comparison always pass.
  The library offers the check as `check_against_manifest(specs, base_manifest)`; fetching the base copy is the
  consumer's CI step. Rejected: reading SSM or CloudFormation at synth, which needs credentials and makes synth
  non hermetic. The manifest records intent, so the docs give the `describe-table` command that verifies it against AWS;
  the library never calls AWS.
- **Defaults are the ones both products already use**, so adoption is zero diff.

## Numbers (measured in iden-q dev, 2026-12-09)

- Multi: 14 tables, 23 GSIs, at most 7 on one table, 6 tables with none, 3 with TTL.
- The same 14 specs in `SingleTable`: 7 distinct GSI slots (GSI1 to GSI7), far below 20; GSI7 is KEYS_ONLY and GSI1 to
  GSI6 are ALL, so the projection conflict rule is exercised by real data.

## Log

(empty until the work starts)
