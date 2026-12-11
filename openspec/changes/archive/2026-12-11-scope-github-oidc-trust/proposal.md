## Why

`GitHubOidc` creates a role whose trust policy conditions only on `aud = sts.amazonaws.com`. That audience is the same for every workflow on github.com, so the role trusts every repository there: anyone who knows the account id can ask GitHub for a token and assume it. A consumer (xtellaris) already scopes the trust by repository and environment by hand; the library should make the safe shape the only shape. Discovery: `docs/discovery/iac-capability` in the marketplace repository, pattern P1.

## What Changes

- `GitHubOidc` takes a required, non empty `repositories` list (`owner/repo`) and an optional `environments` list.
- The trust policy conditions on `aud` and on `sub`: `repo:<owner>/<repo>:*`, or `repo:<owner>/<repo>:environment:<env>` for each listed environment.
- A construct built without `repositories`, with an empty list, with a wildcard or with a malformed entry raises at synth and says how to migrate.
- The role, provider and policy logical ids are unchanged.
- Version 2.0.0 (breaking), with a migration note in the changelog.

## Out of scope

- The permissions the role carries (ECS deploy, ECR, and so on): unchanged here, reviewed separately.
- Thumbprint handling of the provider.
- `job_workflow_ref` and branch level conditions.
- Migrating iden-q or xtellaris to the construct: each product adopts it in its own change after the release.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.

## Consumer risk

Every consumer that instantiates `GitHubOidc` stops synthesising until it passes `repositories`. That is the point (fail closed) and it is a major version, so no consumer upgrades by accident, because consumers pin exactly. Contained by: a message that names the argument and shows the new call; logical ids kept so the update changes the trust document in place; the migration written in the changelog and the PR description.
