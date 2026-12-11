## Why

`RestApiPackage` gives every enrolled route two Lambda resource policy statements: one for the deployed stage and one
for the console test invoke. A feature with both sides therefore adds four statements to its function's policy, and a
function that serves both sides of a feature carries all four. Measured by synthesising two features (two functions, each
serving both sides) with `aws-cdk-lib`: eight `AWS::Lambda::Permission` resources, four per function, differing only in
method, path and stage in the source ARN. A Lambda resource based policy is capped at 20 KB, so the statement count is a
real ceiling for a function that serves many features, and the policy is noise for anyone who audits it.

## What Changes

- `RestApiPackage` accepts `invoke_permissions`, either `"per_route"` or `"per_function"`.
- `"per_route"` is the default and renders exactly what the current version renders: the same permission resources, the
  same logical ids, the same properties.
- `"per_function"` renders one `AWS::Lambda::Permission` for each distinct function, with the source ARN of this API
  (every stage, method and path of this API id), in place of the per route ones.
- Any other value raises at construction and names the accepted values.
- `docs/rest-api.md` describes both forms, what each one allows, and the migration of a deployed stack.

## Out of scope

- Changing the default. A published version is forever: a default that changes the synthesised output is a breaking
  change for every consumer's stacks, whatever the semver says.
- The account scoped grant (`grant_invoke_account_scoped`). It allows every API of the account, which is wider than the
  API this construct owns; the design records why it is not a mode of this option.
- Anything outside `packages/rest_api`, its tests and its docs: the split key construct, the authorizer grant form and
  the `deterministic_references` package are other changes.
- Version bump and release.
- Statements for a Lambda authorizer or for any integration other than the proxy integrations this package creates.

## Consumer risk

Additive and opt in. The default path is the code that runs today, and a test pins the default template (the set of
permission logical ids and their properties) so a later edit cannot move it silently. Contained further by: the new
mode touching only `AWS::Lambda::Permission` resources (a test compares every other resource between the two modes and
finds none different); the value being validated at construction; and the migration being stated, not implied.

Switching a deployed stack from `"per_route"` to `"per_function"` replaces its permissions: CloudFormation creates the
new statement and deletes the old ones in the same update, and an invocation is allowed by either, so there is no
window in which the API cannot invoke the function. That ordering is CloudFormation's documented replacement order for
resources it can create before deleting; it was not exercised against a real account in this change.

Authority: `"per_function"` lets this API id reach the function from any stage, method and path. The API can only call a
function through an integration that names it, and the enrolled routes are the only integrations the package creates, so
the effective reach is the same; a route a consumer adds by hand to the same API for the same function would be allowed
without a statement of its own. The design records this.
