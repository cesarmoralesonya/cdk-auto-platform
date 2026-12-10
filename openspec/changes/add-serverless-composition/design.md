## Context

Style and authentication are independent inputs (D1). The builder is the second layer on top of the catalogue (D3). Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. `architecture` is an optional field of the blueprint, required by the builder

Rejected: A required field on the blueprint: it would break every 1.2.0 consumer; an optional one is additive and the builder still refuses a missing declaration.

### 2. Messaging exists only for `event_driven`

Rejected: Always creating the messaging stack: a synchronous consumer would pay for and own resources it does not use.

### 3. The six cells are one parametrised test

Rejected: Six handwritten tests: they drift, and adding a mechanism would need a new test per style.

## Threat model

Assets: the whole platform's authentication posture. Elevation: a combination that leaves a route open (the matrix test runs the auth aspect on every cell). Denial: the cost report is called, so a choice is visible. A combination the model refuses fails before any resource is built.

Checklist sections that apply: authentication, authorization, infrastructure, cost and denial of service.

## Operations

Observable: the limits report at synth and the API alarms. Rollback: stop passing `architecture`. Post check: the matrix test and the existing-tenant test pass.

## Migration plan

1. Land the declaration, the builder and the matrix (one pull request).
2. Publish a minor version.
3. iden-q adopts the builder in its own change; its first cell is event driven with the request authorizer.

## Risks and trade-offs

The builder is a convenience over the catalogue and can lag it. Mitigation: it only composes public packages, so anything it can do a consumer can write by hand.

## Open questions

None that change what is built.

## Log

Written while doing the work. Findings about the composed pieces are reported here and were not fixed in them.

- **Baseline.** The tasks say a 1.2.0 fixture; the released version is 2.2.0, so the pinned template is the one of 2.2.0
  (`tests/snapshots/serverless_tenant_without_architecture.json`, written before any change).
- **The six cells.** The third column is `custom-authorizer + usage-plan` with key source `AUTHORIZER`, the middleware
  shape of the auth model. The matrix test also builds every protected combination of `all_valid_combinations()` under both
  styles (ten cells), so the two `HEADER` variants and `cognito + usage-plan` are covered too.
- **One authenticator per API.** Neither authorizer pug can build a spec with a public group only, and each refuses the
  other's groups, so two authentication planes on one API (rule A7) cannot be composed from the pieces as they are. The
  builder refuses both with a message; a combining strategy would be a change to the pieces, not to the composition.
- **The limits report ignores the authentication.** `report_serverless_limits` always prices an authorizer function with no
  cache, so a Cognito cell prints $5.98 per million where the same model without the authorizer gives $5.70. The builder
  passes the report through unchanged. It also prices only Cognito identity, never the sign in code of a custom authorizer.
- **Messaging cost is not in the model.** The constants have no price for topics and queues; the cost lines of the event
  driven cells say so.
- **An API with no feature does not synthesise.** CDK refuses an authorizer attached to a REST API with no method, so the
  builder returns the API and the consumer must enrol a feature before synth. The documented examples do.
- **Cross stack functions.** The request authorizer references its function, so the factory builds it in the api stack. A
  feature function in the compute stack reaches the API by `SsmArnPublisher` and `SsmArnReader` and an imported function;
  the matrix test does exactly that and finds no export in any cell.
- **The builder builds no table, function or queue.** `ServerlessBlueprint.tables` is still consumed by the consumer's own
  persistence stack (see `stack_types`); the base stacks are empty and CDK warns that a template with no resources is not
  valid CloudFormation. Whether CloudFormation accepts such an empty stack at deploy was not verified, and needs an account.
- **Atomic refusal.** Everything the plan can check is checked before the first stack. What only a construct can check (an
  identity source the pug refuses, a factory that returns nothing) is caught, the stacks the builder added are removed from
  the app, and the error is raised again, so a refused build leaves the app unchanged.
- **A declaration is validated again at build.** A frozen dataclass can be changed with `object.__setattr__`; a raw string
  style then dropped the messaging stack of an event driven platform and a group stripped of its mechanisms could have
  built an open route. The builder rebuilds the declaration, every group and the spec before anything else.
- **Task 3.2.** The `cdk` command line is not installed in the session that did the work. The same synthesis through
  `App.synth()` of a tenant without an architecture equals the 2.2.0 snapshot, and every template of the new cells is new, so
  the diff is only the new resources; the command itself was not run and the task stays unticked.
- **Task 3.3.** The builder adds no grant of its own (a test pins it), so there are no new simulation commands; those of the
  composed pieces are in their own docs.
- **Release (4.1, 4.2).** Left to the owner by decision. Nothing was released and nothing was archived.
