## Why

The authentication of a serverless API is decided today inside each product's stack code. One product deploys with no authorizer when a context value is missing, and nothing states which combinations are valid. The owner asked for the model of the authentication that can exist and for mechanisms that can be swapped, so the model has to be a typed declaration the constructs consume.

Provenance: C8 (S6), Q3, Q5, Q6; finding X1 of `06-findings-xtellaris.md`. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `models/auth`: `AuthMechanism` (`cognito`, `custom-authorizer`, `usage-plan`), `KeySource` (`header`, `authorizer`), `FailMode` (`closed`, `open` with a reason and a bound), `RouteGroup`, `AuthSpec`.
- Validation of rules A1 to A9 of `04-auth-fit.md` when an `AuthSpec` is built, each failure naming the rule and the way out.
- `docs/auth-model.md`: the model, the rules and the caller kinds, derived from `04-auth-fit.md`.
- A helper that lists every valid combination, used later by the interchangeability matrix test.

## Capabilities

### New Capabilities
- `serverless-auth-model`: a typed model of the authentication mechanisms a serverless API can have and the rules of how they combine, enforced at synth

### Modified Capabilities
None.

## Out of scope

- The constructs that implement each mechanism (their own changes).
- IAM (SigV4) and mutual TLS: named in the model docs as not offered (Q3, Q5).
- Token minting, claims contracts and revocation markers: consumer runtime code.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive: a new module that nothing imports yet. The only risk is a rule that is wrong and later forces a major version; contained by deriving each rule from a cited source and by shipping the model before any construct depends on it.

## Depends on

Nothing. It is the first change of the series: identity before pieces that use it.

Ready: yes
