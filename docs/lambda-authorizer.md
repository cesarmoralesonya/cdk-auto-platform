# Lambda authorizer

`cdk_auto_platform.modules.lambda_authorizer.infrastructure.LambdaAuthorizerPug` builds one API Gateway REQUEST
authorizer backed by a function and implements `RouteAuthorization`, so it is passed to `RestApiPackage` as
`authorization=`. The function code and the token verification are the consumer's. The pug builds no secret, takes no key
value and has no default for any decision.

## Usage

```python
decision = dict(cache_ttl_seconds=0, fail_mode="closed", identity_sources=())
spec = AuthSpec(groups=(
    RouteGroup(name="people", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER,),
               authorizer=CustomAuthorizerSpec(**decision)),
    RouteGroup(name="open", routes=("GET /catalog/*",), public=True),
))
strategy = LambdaAuthorizerPug(stack, LambdaAuthorizerParams(
    function=authorizer_fn, auth_spec=spec, **decision,
    logical_id="...", name="...",     # optional: keep the id and the name already deployed
))
RestApiPackage(stack, "Rest", authorization=strategy, ...)
```

The group declares the decision (A6) and the pug repeats it. They must be equal, so the synthesised authorizer is never
different from what the `AuthSpec` says. A group that uses `cognito` or `usage-plan`, or a spec with no
`custom-authorizer` group, is refused: this pug builds only the request authorizer.

## What it refuses

| Situation | Result |
| --- | --- |
| `cache_ttl_seconds` missing, not an integer, below 0 or above 3,600 | Construction raises |
| Identity sources empty and a TTL above 0 | Raises and explains that the sources are the cache key |
| `fail_mode` missing or not `closed` or `open` | Raises |
| `fail_mode="open"` with no reason or no bound, or a reason that is empty, longer than 200 characters or not one printable line | Raises |
| `fail_mode="closed"` with a reason or a bound | Raises |
| An identity source that is not one API Gateway expression (`method.request.header.X`, `method.request.querystring.X`, `context.X`, `stageVariables.X`) | Raises: a comma or a newline would add or hide a source |
| `logical_id` that is not alphanumeric, or a `name` that is empty, multi line or longer than 128 characters | Raises |
| A route group that differs from the pug's decision, is `cognito`, is metered, or does not belong to the `AuthSpec` | Raises and names the group |
| A public route group asked for method options | Raises: a public route carries no authorizer |

## Fail mode

The mode is a declaration the construct records, not behaviour it injects. The function decides what to do when its own
dependencies fail, and the consumer tests that. The construct writes the mode, and for `open` the reason and the bound,
into the `Metadata` of the authorizer resource under the key `FailMode` and exposes it as `pug.description`.
`AWS::ApiGateway::Authorizer` has no Description property (checked against aws-cdk-lib 2.278.0), which is why the record
is resource metadata.

## Cache, latency and cost

| Setting | Effect | Source |
| --- | --- | --- |
| TTL 0, no identity sources | The function runs on every request, including unauthenticated ones. This is the shape iden-q uses | `02-nonfunctional.md` (iden-q code) |
| TTL 1 to 3,600, at least one identity source | The decision is cached per value of the identity sources. A cached allow outlives a revocation by up to the TTL | [Lambda authorizers](https://docs.aws.amazon.com/apigateway/latest/developerguide/configure-api-gateway-lambda-authorization-with-console.html), read on 2026-12-10 for `02-nonfunctional.md` |
| Ceiling 3,600 s | The cache TTL cannot be raised above 3,600 seconds | same page; `apigw_authorizer_cache_ttl_max` in `docs/serverless-limits.md`, state "carried over, not re-read" |
| Cost at TTL 0 | $0.28 per million requests for a 20 ms, 256 MB function plus the request fee, about $28 per month at 100 million requests | `docs/serverless-limits.md`, table of the request path |
| Latency at TTL 0 | One extra function invocation in the request path. **No millisecond figure was measured**, so none is stated | `02-nonfunctional.md`, latency row |

With a TTL above 0 the policy the function returns is reused for every method of the API, so it must cover every method the caller may reach (a policy for one method makes the others answer 403 until the entry expires). Source: the Lambda authorizers page above, as carried in `04-auth-fit.md`.

Cache hit rates and cold start time are not measured here. Provisioned concurrency for the authorizer is the consumer's lever.

## The invoke permission

The permission that lets API Gateway call the function is one `AWS::Lambda::Permission` whose source ARN is
`arn:<partition>:execute-api:<region>:<account>:<api id>/authorizers/<authorizer id>`. It does not grow with the number
of methods and it does not name every API of the account.

The owner runs these checks after a deploy. They were not run when this was written (they need an AWS account). Replace the angle brackets.

```bash
# Allowed: one API Gateway statement whose source ARN ends in /authorizers/<authorizer id>
aws lambda get-policy --function-name <authorizer function> --query Policy --output text \
  | jq '.Statement[] | select(.Principal.Service == "apigateway.amazonaws.com") | {Action, Condition}'

# Denied: no API Gateway statement may name anything but one authorizer (expected output: 0)
aws lambda get-policy --function-name <authorizer function> --query Policy --output text \
  | jq '[.Statement[] | select(.Principal.Service == "apigateway.amazonaws.com")
        | select(.Condition.ArnLike["AWS:SourceArn"] | test("/authorizers/[^/*]+$") | not)] | length'
```

Post check for the stack: a request with no token is refused (401 or 403) and the authorizer function's `Invocations`
metric rises by one when the TTL is 0.

## No identity source with a TTL of 0

`identity_sources=()` with `cache_ttl_seconds=0` is accepted and renders `AuthorizerResultTtlInSeconds: 0`,
`IdentitySource: ""` (the key is present with an empty string, as CDK writes it for an empty list) and `Type: REQUEST`,
equal to a request authorizer built by hand with no identity source and a TTL of 0 (`tests/rest_api/test_adoption_shape.py`,
measured against a deployed product template on 2026-12-11, aws-cdk-lib 2.253.0). A TTL above 0 with no source is refused.

CloudFormation acceptance: the CloudFormation reference for `AWS::ApiGateway::Authorizer` (read 2026-12-11) says the identity
source is required for a REQUEST authorizer when authorization caching is enabled, and that a TTL of 0 disables caching, so
the source is not required at 0. A product that deploys this shape accepted it. No template validation or change set was run
for this library and no account was available: the first deploy after adoption is the check.

What a hand built authorizer does not have: the `Metadata.FailMode` record, and the construct id `Authorizer` in
`aws:cdk:path`. Both show in a whole template diff.

## Adopting an existing authorizer

`logical_id` keeps the CloudFormation logical id and `name` keeps the authorizer name. Changing an authorizer `Type`
forces a replacement, and the logical id decides whether CloudFormation sequences it safely, so keep both ids unless a
replacement is intended. Rollback is a revert to the previous version with the same logical id.
