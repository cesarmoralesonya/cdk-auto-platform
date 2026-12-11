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

- 3.2: the change adds no resource and the library has no `cdk synth` fixture it touches, so there is no template to diff; the full test suite, which includes the existing snapshots, passes unchanged.
- 3.3: no IAM grant is added, so there are no simulation commands to write.
- Public groups are not required to declare a throttle: the spec only says a throttle is allowed. Requiring it would be a new rule for the owner to decide.
- Duplicate route strings across groups and duplicate group names are refused as part of A1, since two groups on one route would mean two authenticators.
- Open fail mode carries `open_bound_seconds`, a positive integer, as the bound; the spec did not fix its unit.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 20, commit `5eeac84`.
- Release: shipped in `Version updated from 1.2.0 to 2.0.0` (commit `ed94b6a`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- Corner case and security reports exist under `corner-cases/` and `security/` (retroactive, PR 29, commit aba26b6); they state that they are not the official gate.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
