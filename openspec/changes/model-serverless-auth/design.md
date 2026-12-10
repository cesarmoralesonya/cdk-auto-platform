## Context

Authentication is the shared concern of the series, so it is modelled before any construct. The two reference products authenticate differently (a managed user pool, a request authorizer) and the owner wants either on either architecture. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. The model is data validated at construction, not a set of flags on the API construct

Rejected: Flags such as `use_cognito=True`: they cannot express two planes on one API or a meter on top of an authenticator, and they would grow with every mechanism.

### 2. `public` is a route group declaration, not a mechanism

Rejected: A fourth enum member: it would let `public` combine with a meter or an authorizer as if it were authentication, which is what `auth-fit` calls a decision, not an absence of one.

### 3. Fail mode and cache TTL have no default

Rejected: Defaults of `closed` and 300 seconds: a default hides the one place iden-q deliberately fails open and the cost of a cached allow after revocation.

### 4. A key value has no field anywhere in the model

Rejected: Accepting a value and refusing it later: a field that exists gets used, and the value would reach the template and version control.

## Threat model

Assets: the decision of who may call each route. Entry points: none at runtime; the model is evaluated at synth. Trust boundary: the consumer's declaration against the library's rules. Abuse cases: an API with no declaration (refused, A2), a meter standing alone (refused, A4), a key value passed in (no field), a fail open without reason (refused, A6). Elevation: a mis-modelled combination that leaves a route open is the one threat; each rule has a negative test.

Checklist sections that apply: authentication, authorization, infrastructure, errors.

## Operations

Observable: a raised error at synth that names the rule and the route group. Rollback: remove the import; nothing is deployed by this change. Post check: the guard test that builds all valid combinations passes.

## Migration plan

1. Land the model and its tests (one pull request).
2. Publish a minor version.
3. Later changes import it; none is required to adopt it.

## Risks and trade-offs

Rules A1 to A9 are the library's reading of `auth-fit`; a consumer with a legitimate exception has no escape hatch. Mitigation: the exception is a new rule with an owner decision, not a flag.

## Open questions

None that change what is built.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
