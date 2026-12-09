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

Empty until the work starts; each task writes what it taught that this design did not say.
