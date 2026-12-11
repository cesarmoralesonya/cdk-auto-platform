## Why

iden-q's `core_services` is a 1,406 line construct: the generic part creates a command and a query function per feature with environment, table access and sweeps, and about 35 helpers attach product specific grants. xtellaris has its own 396 line copy. Extracting the generic part, with the product grants kept in the product, is what the owner asked for.

Provenance: C9 (S7), Q7, D5. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `packages/cqrs_functions`: `FeatureSite` (domain, feature, kind) and `CqrsFunctions`, which builds the functions with `LambdaPug`, parameters for memory and timeout, and the base environment.
- A hook per function, a callable that receives the site and the function; the package attaches nothing beyond logging and the declared table access.
- Table access through the table components of `dynamodb_tables`, by declaration.
- Duplicate features raise; logical ids come from parameters.

## Capabilities

### New Capabilities
- `cqrs-functions`: a package that creates one function per command and per query of a feature, injects environment and calls product hooks for grants

### Modified Capabilities
None.

## Out of scope

- The Stripe, token MAC, mesh stream, web push, Cost Explorer, vault blob and subscription grants: they stay in iden-q behind the hook (Q7).
- Scheduled sweeps: `CronTrigger` and `LambdaPug` already exist in the library.
- Function code and images.
- Moving xtellaris: read only.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

The largest extraction and the likeliest to move a logical id. Contained by a spike first, the zero diff gate on iden-q and by shipping behind parameters that keep ids.

## Depends on

`add-serverless-stack-layout`, `add-lambda-build-context` and `add-deterministic-references` (proposed).

Ready: yes
