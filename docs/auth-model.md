# Authentication model

The typed model of the authentication a serverless API can have lives in `cdk_auto_platform.models.auth`. It is data
validated when built; constructs added later consume it. Derived from `docs/discovery/composable-reference-architectures/04-auth-fit.md`.

## Nouns

- **Caller kind**: who calls (end user, service of the estate, external partner middleware, anyone on a public route).
- **Mechanism** (`AuthMechanism`): `cognito`, `custom-authorizer`, `usage-plan`.
- **Route group** (`RouteGroup`): the routes a combination of authenticator and meter protects. `public` is a declaration of the group (`public=True`), not a mechanism.
- **Spec** (`AuthSpec`): the groups of one API.

IAM (SigV4) and mutual TLS are not offered.

## Rules enforced when the spec is built

| ID | Rule |
| --- | --- |
| A1 | A route group has exactly one authenticator: `cognito`, `custom-authorizer` or `public`. One authorizer per method is the API Gateway rule |
| A2 | An `AuthSpec` with no groups, or a route no group covers, raises and names the route |
| A3 | `cognito` raises without a user pool reference; it never skips itself |
| A4 | `usage-plan` is a meter on top of an authenticator, never alone, unless the group is `public` and declares `abuse_protection` |
| A5 | `usage-plan` needs a key source: `header` or `authorizer`; `authorizer` requires `custom-authorizer` on that group |
| A6 | `custom-authorizer` takes cache TTL (0 to 3600 seconds), identity sources and fail mode with no default; `open` needs a reason and a bound |
| A7 | Different authentication planes coexist on one API only on different route groups |
| A8 | A key value is never an input: no type of the model has a field for it |
| A9 | `OPTIONS` is the only keyless method inside a metered group (`PREFLIGHT_METHOD`) |

## Valid combinations

`all_valid_combinations(user_pool, authorizer)` returns one route group for each valid pair of authenticator and meter:
seven in all (`cognito` and `custom-authorizer`, each alone or with `usage-plan` and key source `header`;
`custom-authorizer` with `usage-plan` and key source `authorizer`; `public` alone or with `usage-plan` as abuse protection).

## Errors

Each failure raises `ValueError` naming the rule id, the route group and the way out. A key value passed as an argument raises `TypeError`.
