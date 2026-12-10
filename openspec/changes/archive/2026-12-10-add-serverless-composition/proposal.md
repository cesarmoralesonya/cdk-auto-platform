## Why

With the packages in place the owner can mount a synchronous or an event driven stack with any authentication. A declaration on the blueprint, and a builder that reads it, are what make that a configuration instead of hand written stacks, in the plug and play shape of the library's blueprints.

Provenance: C2, C3, C4 (S2, S3, S4), Q1, Q2, Q6; decisions D1 and D3. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `ServerlessArchitecture(style, auth)` with `style` one of `synchronous` and `event_driven`, and `auth` an `AuthSpec`.
- `ServerlessBlueprint` accepts an optional `architecture`; its existing arguments and validation do not change.
- `ServerlessPlatformBuilder` creates the concerns the style needs (messaging only for `event_driven`), wires the REST API with the chosen authorization strategy and calls the limits report.
- A test that builds all six cells of the interchangeability matrix from one fixture.

## Capabilities

### New Capabilities
- `serverless-composition`: a declaration of the architecture style and authentication that builds any valid combination from the library's packages

### Modified Capabilities
None.

## Out of scope

- Product specific content of any stack.
- The adoption in iden-q, which is its own change after the release.
- Re-laying out the ECS blueprint.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive: a blueprint without an architecture behaves exactly as in 1.2.0, and a test pins it. The risk is the matrix growing; contained by building it from the model's `all_valid_combinations()`.

## Depends on

`model-serverless-auth`, `report-serverless-limits-at-synth`, `add-serverless-stack-layout`, `add-rest-api-package`, `add-cognito-authorizer`, `add-lambda-authorizer`, `add-usage-plans`, `add-cqrs-functions-package`, `add-domain-events-package`.

Ready: yes
