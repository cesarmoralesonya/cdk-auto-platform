## Decisions

- **One option, `invoke_permissions`, two values, default `"per_route"`.** The default keeps today's resources and
  logical ids. Rejected: making `"per_function"` the default, which deletes and recreates every permission of every
  deployed consumer and changes their resource policy shape without being asked. Rejected: a boolean such as
  `collapse_permissions`, because a third form would need a second flag and the value names what is built.
- **`"per_function"` is one permission per distinct function, scoped to this API id.** The source ARN is
  `arn:<partition>:execute-api:<region>:<account>:<api id>/*/*/*`, which is the stage, test invoke and every method
  and path of this API only. It is the smallest set that stays correct: fewer than one per function would leave a
  function uninvokable, and the per route statements add nothing the API id scope does not already allow, because the
  API reaches a function only through an integration naming it. Rejected: one permission per function and side, which
  is still two per feature for a function serving both and keeps the count growing with features. Rejected: one
  permission per function and stage, which keeps the test invoke statement separate for no reduction in authority.
- **Not the account scoped grant.** `grant_invoke_account_scoped` allows any API of the account and region. This
  construct owns one API id, so scoping to the account would widen authority for the sake of removing a reference the
  construct does not have a problem with. Its reason to exist, a circular stack reference from a permission that names
  the API id, does not arise here for functions in the API's stack. Rejected as a third value of the option for that
  reason; a consumer who wants that posture calls the grant itself, on a function the package does not wire. Whether the
  library should offer it as a mode is an owner decision, noted below, and nothing here prevents adding it later.
- **The permission lives under the package, not under the function or the method.** Its id is derived from the
  function's unique node id, so it is stable while the function keeps its path, and it sits in the stack of the API. For
  a function in another stack that places the dependency from the API stack to the function stack, which the
  integration URI already needs, so no new cycle appears. Rejected: placing it under the function, which for a function
  of another stack puts a reference to the API id in the function's stack and closes a cycle.
- **Suppress the per route permissions by removing the ones the integration created, not by hand building the
  integration.** `LambdaIntegration` is kept so the integration resource is byte identical in both modes. Its
  permissions are the `CfnPermission` children of the method; they are removed after `add_method`. Rejected: a raw
  `Integration` with a hand written URI, which would risk the integration resource and the uri in the template.
- **A function the integration cannot grant (an imported function without permission rights) gets no statement in
  either mode.** In `"per_route"` CDK silently adds none; `"per_function"` mirrors that by adding a statement only for a
  function whose integration created one, so the two modes never differ in who is granted.
- **An unknown value raises at construction** with the two accepted values. Rejected: falling back to the default,
  which hides a typo in a security relevant setting.

## Owner questions

- Should a third value, `"account_scoped"`, exist for stacks where the API id reference is a problem? It widens the
  grant to the account and needs a concrete environment, so it is left out until the owner decides it is wanted.

## Log

- 2026-12-10: the measured shape (four statements per feature, two per route, the second for `test-invoke-stage`)
  is from `aws-cdk-lib` as installed in this session. The 20 KB policy ceiling is from the Lambda documentation and was
  not reached by a real function here. CloudFormation's replacement order and that API Gateway accepts the wildcard
  source ARN were not exercised against an account (none available).

### Closure (housekeeping, 2026-12-11)

- Merge: PR 49, commit `f05c513`.
- Release: shipped in `Version updated from 2.3.0 to 2.4.0` (commit `545413f`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder.
- Not verified, carried from the Log above: CloudFormation's replacement order and API Gateway accepting the wildcard source ARN were never exercised against an account. Checked by the owner in a dev deploy.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
