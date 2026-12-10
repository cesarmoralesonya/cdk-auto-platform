## Why

`grant_invoke_account_scoped` creates a `AWS::Lambda::Permission` whose source ARN is `arn:{partition}:execute-api:{region}:{account}:*/*/*/*`. That is the shape API Gateway uses when it invokes an integration: `api-id/stage/method/path`. A REQUEST authorizer is invoked with a different source ARN, `arn:aws:execute-api:{region}:{account}:{api-id}/authorizers/{authorizer-id}` (the AWS documented form), which has two slashes. `*/*/*/*` needs three slashes and does not match it, so a consumer that applies the existing grant to an authorizer function makes every protected route answer 500. The iden-q adoption found this and keeps a local grant for its authorizer. Each product that adopts the library will meet the same trap.

## What Changes

- Add `grant_authorizer_invoke_account_scoped(function, *, permission_id="ApiGatewayAuthorizerInvoke")` next to `grant_invoke_account_scoped`.
- It creates a `AWS::Lambda::Permission` with principal `apigateway.amazonaws.com`, `SourceAccount` set to the stack account and `SourceArn` `arn:{partition}:execute-api:{region}:{account}:*/authorizers/*`.
- It shares the concrete account and region check with the existing grant and fails closed the same way.
- The default permission id differs from the integration grant, so both grants can sit on one function without a logical id clash.
- Document the two grants side by side in `docs/stack-pattern.md`, including which one an authorizer needs.

## Out of scope

- Any change to `grant_invoke_account_scoped`: its signature, logical id, source ARN and tests stay as they are.
- A per API or per authorizer grant (needs the ids and so a stack dependency); the existing doc already names it as the alternative.
- Migrating iden-q or any other product off its local grant: each product adopts the function in its own change after a release.
- Version bump and release: done by the owner through the release workflow, not in this change.
- Authorizer constructs (`lambda-authorizer`, `add-cognito-authorizer`) and the REST API package: untouched.

## Consumer risk

Additive. No existing synthesised output changes: the existing function is not edited in behaviour, and its logical id default stays `ApiGatewayInvoke`. Consumers who do not call the new function see an identical template. The residual risks are contained as follows:

- The wildcard API id admits every authorizer of the account and region, like the integration grant admits every API. This is documented, and the per API grant stays the stricter alternative.
- The pattern is asserted against the AWS documented format only. Real acceptance by API Gateway was NOT verified because no AWS account is available to this change. The first consumer deploy is the real check; the proposal and docs say so.
- A consumer that already holds a local grant with the default new id would collide on the logical id: the docs tell them to keep their own id until they migrate.
