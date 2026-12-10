## Context

From the discovery in the marketplace repository (`docs/discovery/iac-capability`), validated at Gate A on 2026-12-09.

## Decisions

### 1. A name builder with a prefix parameter

Rejected: A fixed naming scheme in the library. Existing deployed names would change on adoption, which renames resources.

### 2. SSM parameters instead of exports

Rejected: CloudFormation exports. An export blocks changing or deleting the exporting resource while it is imported.

### 3. Account scoped wildcard for invoke

Rejected: Reference the API id. The API id does not exist when the function is created and the link would be a circular stack dependency.

## Threat model

Tampering: a writer with `ssm:PutParameter` on the path redirects an invoke target; the path is deterministic so a grant can be scoped to it. Elevation: the wildcard invoke permission is limited to the account, region and the `apigateway.amazonaws.com` principal. Information disclosure: ARNs are not secrets but are not logged by the construct.

## Operations

Deploy order: the publishing stack first, the reading stack after it, by `add_dependency` only. Failure mode: a reader deployed before the publisher fails at deploy with the missing parameter name in the message. Rollback: deleting the publisher breaks the reader, which the docs say.

## Log

- `ssm_parameter_name` was added beside `deterministic_name`: the SSM path uses `/` as separator and a different length limit (1011), so one builder with a separator flag would have hidden two rule sets.
- `grant_invoke_account_scoped` raises on a stack without a concrete account and region. The plan did not say it, but an environment agnostic stack would force a wildcard account, which the requirement forbids.
- `SsmArnReader` uses a CloudFormation SSM parameter type, so a missing parameter fails at deploy and the message names it. It is a `Construct` (not a subclass) because the value is a token, not a resource.
- The two stack synth test filters the `BootstrapVersion` parameter that CDK adds to environment specific stacks.
- The guard test matches `iden-q` and similar strings, not `iden`, which would flag `identity`.
- Task 4.1 (release) is pending: the owner dispatches releases one at a time. The commit trailer of the first pull request names another session link; fixing it needed a force push, which the rules forbid.
- Pull request 19 was merged by the owner after the auto merge call was denied by the permission classifier.
- No real consumer synth diff was run; quality and security scanners were not installed.
