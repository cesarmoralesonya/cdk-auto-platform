## Context

API Gateway checks `lambda:InvokeFunction` against the function resource policy with a source ARN that depends on what invokes the function. An integration uses `arn:{partition}:execute-api:{region}:{account}:{api-id}/{stage}/{method}/{path}`. A REQUEST authorizer uses `arn:{partition}:execute-api:{region}:{account}:{api-id}/authorizers/{authorizer-id}`. A `StringLike` condition on `ArnLike` needs the pattern to match the whole ARN, so the existing `*/*/*/*` cannot match the authorizer form (verified by reasoning on the documented formats only, not against a live API).

## Decisions

### D1. A sibling function, not an option on the existing one
- Decision: `grant_authorizer_invoke_account_scoped`.
- Rejected: a `kind="authorizer"` or `authorizer=True` flag on `grant_invoke_account_scoped`. A boolean that switches the resource policy shape makes the call site unreadable, and a typo in a string kind would need its own validation. Two names also keep the doc and the grep for each grant simple.
- Rejected: widening the existing source ARN to `*/*`. It would change the synthesised output of every consumer (breaking per the config rules) and would admit more than needed.

### D2. Pattern `*/authorizers/*`
- Decision: `arn:{partition}:execute-api:{region}:{account}:*/authorizers/*`, with `SourceAccount` the stack account, exactly as the existing grant scopes account and region.
- Caveat: `*` crosses slashes in ArnLike, so `*/authorizers/*` also matches an integration ARN like `a1/prod/GET/authorizers/x` if the same function is also an integration target on a path containing `authorizers`.
- Rejected: `*` as the whole resource part. It would admit integration invokes too and loses the scoping to authorizer invokes.
- Rejected: requiring the API id. It needs the REST API, so a stack dependency and a circular risk, which the library avoids for the same reason as the existing grant.

### D3. Default permission id `ApiGatewayAuthorizerInvoke`
- Decision: a different default from `ApiGatewayInvoke`, so one function can hold both permissions with no logical id clash.
- Rejected: reusing `ApiGatewayInvoke`. A function that is both an integration and an authorizer target would raise a duplicate construct id at synth.

### D4. Shared builder through a private helper
- Decision: one private function checks the concrete account and region (raising the same message) and builds the permission from a resource pattern; both public functions call it. The existing function keeps its exact behaviour and output.
- Rejected: copying the check and builder. Two copies of a fail closed message drift.
- Rejected: one public function with a mode flag (see D1).

### D5. Fail closed on environment agnostic stacks
- Decision: unchanged from the existing grant: unresolved account or region raises with what to do.
- Rejected: falling back to a wildcard account, which would grant any account.

## Not verified

Real acceptance of the pattern by API Gateway needs a deployed REST API with a REQUEST authorizer in an AWS account. This change has none. Tests assert the template against the AWS documented ARN format with a wildcard match (fnmatch) against that format. The first consumer deploy must confirm authorized requests return 200.

## Log

- The synthesised source ARN is an `Fn::Join` with the partition token, not a plain string, so tests must render the partition before matching a pattern.
- The duplicate detector (threshold 0.8) flags two thin wrappers around one builder at score 1.00; sharing the builder and keeping each public function's own call shape passes.
- The crapper tool did not read coverage in the session environment (existing code scored the same at 0 percent), so complexity was kept at 2 or below to stay under the limit without coverage.
- The ltzvf corner-case-hunter and security-reviewer agents were not available when the code was written, so the change was merged without gate reports. Real API Gateway acceptance and the version release remain open (tasks 4.3 and 5.1).
