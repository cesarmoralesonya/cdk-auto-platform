## Why

iden-q splits its platform into one stack per concern (persistence, messaging, compute, API, observability) with an explicit dependency order, and that split is what keeps stacks independently deployable and diffs small. The library has no such layout for serverless, so each product rebuilds it. The owner asked that the iden-q distribution be applied across the library.

Provenance: C13 (Q2), D4 of `03-architecture-fit.md`. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `stacks/serverless`: `PersistenceStack`, `MessagingStack`, `ComputeStack`, `ApiStack`, `ObservabilityStack` as base classes with the shared tagging and naming of the existing `TagRulesBuilder`.
- `ServerlessStacks.build(app, tenant, concerns)` creates the requested concerns and encodes the order: messaging and compute after persistence, compute after messaging, API after compute, observability independent.
- Cross stack references by deterministic name only, using `add-deterministic-references`; no CloudFormation exports.
- `docs/stack-layout.md`, and a guard test that a stack module outside the layout fails.

## Capabilities

### New Capabilities
- `serverless-stack-layout`: one base stack per concern, the dependency order between them and a guard that new stacks follow the layout

### Modified Capabilities
None.

## Out of scope

- Re-laying out the existing ECS stacks (`core_stack`, `shared_stack`): they keep working; this is recorded as not decided at Gate B.
- `cicd` and `ci_runner` stacks: hand deployed, outside the builder.
- What each stack contains: later changes.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive. A consumer keeps its own stacks untouched. The risk is a base class whose constructor ties a consumer's stack ids to the library's; contained by taking the stack id as a parameter so an adopter keeps its ids.

## Depends on

`add-deterministic-references` (proposed, tasks 1 to 10) for the name builder.

Ready: yes
