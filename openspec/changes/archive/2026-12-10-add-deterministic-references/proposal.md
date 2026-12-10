## Why

The serverless stack pattern in `docs/stack-pattern.md` says resources are referenced by deterministic name and never by CloudFormation export, but offers no construct: each product rewrites the name builder and the SSM hand off for Lambda ARNs (which are not deterministic). Pattern P2 in the discovery. A shared helper removes the copy and keeps stacks independently deployable.

## What Changes

- `deterministic_name(tenant, kind, *parts)` builds a validated, length checked name from the tenant parts.
- `SsmArnPublisher` writes a value (a Lambda ARN) to a deterministic SSM parameter path; `SsmArnReader` reads it back without a stack export.
- `grant_invoke_account_scoped` lets API Gateway invoke without knowing the API id, scoped to the account and region.
- All additive: no existing construct changes.

## Out of scope

- Table and topic providers (they depend on product naming); only the generic name builder and the SSM hand off are included.
- Migrating iden-q or xtellaris to the construct: each product adopts it in its own change after the release.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.

## Consumer risk

Additive, so no consumer changes unless it opts in. Contained by keeping the name format a parameter (a consumer with existing deployed names passes its own prefix) so adopting it never renames a resource.
