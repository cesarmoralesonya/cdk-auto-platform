# Usage plans

`cdk_auto_platform.packages.usage_plans.UsagePlans` builds the usage plans of one REST API: one plan per tier, attached to
the stage of that API in the same stack. A plan **meters and limits a caller that something else authenticated**. It is a
fairness tool, not a security control: a key identifies a caller for the meter, it does not prove who the caller is (rule
A4). The package creates plans only. No key resource is created, no key value is accepted by any argument, and a key value
never appears in a template or in a log.

## Usage

```python
spec = AuthSpec(groups=(
    RouteGroup(name="partners", routes=("ANY /orders/*",),
               mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER, AuthMechanism.USAGE_PLAN),
               key_source=KeySource.AUTHORIZER,                 # or KeySource.HEADER
               authorizer=CustomAuthorizerSpec(cache_ttl_seconds=0, fail_mode="closed")),
    RouteGroup(name="open", routes=("GET /catalog/*",), public=True),
))

# 1. the authenticator is built from the same spec without its meters
authenticator = LambdaAuthorizerPug(stack, LambdaAuthorizerParams(
    function=authorizer_fn, auth_spec=unmetered_spec(spec), cache_ttl_seconds=0, fail_mode="closed"))

# 2. the metered strategy wraps it and keeps the full spec
strategy = MeteredAuthorization(authenticator, spec)
api = RestApiPackage(stack, "Rest", authorization=strategy, ...)
api.enrol_feature("orders", commands=orders_command_fn, queries=orders_query_fn)

# 3. the plans, in the same stack as the API
plans = UsagePlans(stack, "Plans", api=api, tiers=(
    PlanTier(name="gold", rate_limit=50, burst_limit=100, quota_limit=100_000, quota_period=QuotaPeriod.MONTH),
    PlanTier(name="basic", rate_limit=5, burst_limit=10, quota_limit=1_000, quota_period="DAY"),
))

# 4. keys are data created at runtime by this role, with the narrow grant
plans.grant_manage_keys(key_issuer_role)

# 5. optional: an access log line with the key id, for per caller usage
plans.log_key_usage(apigw.LogGroupLogDestination(log_group))
```

Every tier is written by the consumer: the library has no default for a rate, a burst, a quota or a period. The same
`PlanTier` model works with Cognito (`CognitoAuthorizerPug` built from `unmetered_spec(spec)`, key source `HEADER`).

## What the package does

| Concern | Behaviour |
| --- | --- |
| Plans | One `AWS::ApiGateway::UsagePlan` per tier, with the rate, burst, quota and period, attached to the stage of this API. It must be built in the stack of the API, so a plan never outlives or follows a stage in another stack |
| Key source | The API gets `ApiKeySourceType` of `HEADER` or `AUTHORIZER`. It is one setting per API, so every metered group of an API must use the same source; two sources raise and name the groups |
| `AUTHORIZER` | Accepted only when the strategy is the request authorizer (`add-lambda-authorizer`); on Cognito it raises and offers `KeySource.HEADER` |
| Methods | Every method of a metered group requires the key, including a public group declared as abuse protection, except the CORS preflight `OPTIONS` (rule A9). A method that does not fails synth and names the method |
| Template | No `AWS::ApiGateway::ApiKey` and no `AWS::ApiGateway::UsagePlanKey` is created. A key with a literal value, or a key attached to a plan of this API, added to the stack fails synth |
| One per API | A second `UsagePlans` for the same API raises |

## The key source `AUTHORIZER` is the preferred one

With `HEADER` the partner holds a key, and a leaked key is a theft of quota. With `AUTHORIZER` the request authorizer
authenticates the caller and returns the key to meter it with, so the partner never holds a key and a stolen token is the
one thing to revoke. The authorizer result cache holds a decision, and therefore the key, for its TTL (at most 3,600
seconds), so a change of key reaches the API after that time.

## Issuing keys (runtime, not infrastructure)

`grant_manage_keys(grantee)` allows exactly three things:

| Allowed action | Resource | Why |
| --- | --- | --- |
| `apigateway:POST` | `arn:aws:apigateway:<region>::/apikeys` | Create a key |
| `apigateway:PATCH` | `arn:aws:apigateway:<region>::/apikeys/*` | Update a key (disable, enable, rename) |
| `apigateway:POST` | `arn:aws:apigateway:<region>::/usageplans/<plan id>/keys`, one per plan of this API | Attach a key to a plan |

It does not allow deleting a plan or a key, changing a plan (a role that could change a plan could raise its own quota),
reading, or attaching a key to a plan of another API. Two limits of API Gateway itself remain and are not hidden:

- A key belongs to no API until it is attached, so **creating** a key cannot be limited to this API.
- Key ARNs carry no API, so **updating** a key is allowed on any key of the account in the Region. Review who holds this
  grant as you would review a role that can disable any key.

### IAM simulation commands (the owner runs them)

Replace the placeholders. The role is the one that received the grant; the plan id is the physical id of a plan of this API
(`aws apigateway get-usage-plans`).

```bash
ROLE=arn:aws:iam::<account>:role/<key issuer role>
REGION=<region>
PLAN=<plan id of this API>
OTHER=<plan id of another API>

# Allowed: all three must answer "allowed"
aws iam simulate-principal-policy --policy-source-arn "$ROLE" --action-names apigateway:POST \
  --resource-arns "arn:aws:apigateway:$REGION::/apikeys" "arn:aws:apigateway:$REGION::/usageplans/$PLAN/keys" \
  --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
aws iam simulate-principal-policy --policy-source-arn "$ROLE" --action-names apigateway:PATCH \
  --resource-arns "arn:aws:apigateway:$REGION::/apikeys/<a key id>" \
  --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table

# Denied: every row must answer "implicitDeny"
aws iam simulate-principal-policy --policy-source-arn "$ROLE" --action-names apigateway:DELETE \
  --resource-arns "arn:aws:apigateway:$REGION::/usageplans/$PLAN" "arn:aws:apigateway:$REGION::/apikeys/<a key id>" \
  --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
aws iam simulate-principal-policy --policy-source-arn "$ROLE" --action-names apigateway:PATCH \
  --resource-arns "arn:aws:apigateway:$REGION::/usageplans/$PLAN" \
  --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
aws iam simulate-principal-policy --policy-source-arn "$ROLE" --action-names apigateway:POST \
  --resource-arns "arn:aws:apigateway:$REGION::/usageplans/$OTHER/keys" \
  --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
```

None of this was run by the change that added the package: it needs an AWS account. It is item 6 of the verification debt
in the design Log.

## Account limits

| Limit | Value | Source |
| --- | --- | --- |
| Usage plans per Region | 300 | General Reference, API Gateway quotas, `https://docs.aws.amazon.com/general/latest/gr/apigateway.html`, as read by `docs/discovery/composable-reference-architectures/02-nonfunctional.md` (2026-12-10) |
| Plans one key may be in | 10 | Same |
| API keys per account per Region | 10,000, **not adjustable** | Same. Past 10,000 keys a second account or another mechanism is needed |
| Authorizer result cache | default 300 s, maximum 3,600 s, cannot be raised; the identity sources are the cache key | Lambda authorizers, `https://docs.aws.amazon.com/apigateway/latest/developerguide/configure-api-gateway-lambda-authorization-with-console.html`, as read by `docs/discovery/composable-reference-architectures/04-auth-fit.md` |

The numbers were taken from those two discovery documents. The AWS pages were not fetched again by this change; check them
when a limit decides a design.

## 401, 403 and 429 are different answers

| Status | Meaning | Who sees it |
| --- | --- | --- |
| 401 | The authorizer did not authenticate the caller (no or invalid credential) | Callers of an authorized method, before any key is looked at |
| 403 | The caller is authenticated and refused, or a method of a metered group was called without a valid key, or with a key that is not in a plan of this stage | A caller with no key, a disabled key, or a key outside the plans |
| 429 | The plan rate or burst was exceeded, or the quota of the period was used | A caller that is within its rights but over its plan |

These follow the AWS documentation and the `auth-usage-plans` reference; none of them was exercised on a live API by this
change (items 2 and 3 of the verification debt). A 429 is the signal a plan works: count them per key id from the access
log, and alarm on them per plan.

## The key id in the log

`key_usage_log_format()` is a JSON access log line with `requestId`, `requestTime`, `httpMethod`, `resourcePath`, `status`,
`responseLatency` and `apiKeyId` (`$context.identity.apiKeyId`). It records the key **id**, never the key value, the key
header or a token. `plans.log_key_usage(destination)` puts it on the stage. API Gateway needs an account level CloudWatch
role to write access logs; the REST API package never creates one (`cloud_watch_role=False`), so it is the account owner's.

## What a plan is not

- **Not authentication.** A usage plan is a meter on top of an authenticator, never alone. The only exception is a public
  group declared as abuse protection (`public=True, abuse_protection=True`), where the key limits an anonymous caller and
  identifies nobody.
- **Not exact.** Throttling is best effort and a burst may slightly exceed the number. The usage API lags and is
  approximate: do not bill from it; bill from the consumer's own metering.
- **Not above the stage throttle.** The stage throttle and the account throttle of the Region still cap the sum of every
  plan: plans whose rates add up to more than the stage throttle cannot all be served.
- **Not per endpoint.** A limit on `{proxy+}` applies to every sub path of that proxy. An endpoint that is much more
  expensive than its siblings needs its own resource, or a limit inside the function.
- **Not a rollback switch.** Do not detach a plan from the stage while its methods still require the key: a key that is in
  no plan of the stage is refused, so every caller would get 403. To remove metering, take the group out of the metered
  mechanisms in the `AuthSpec` and deploy (the methods stop requiring the key), and delete the plans afterwards.

## What it refuses

| Situation | Result |
| --- | --- |
| A tier without a name, rate, burst, quota or period, or with a number that is not a positive integer | Construction raises and names the argument |
| A plan without an API, a stage or a tier, or a stage that is not the stage of the API | Raises |
| A plan built in another stack than its stage | Raises |
| No tier, a repeated tier name, or an object that is not a `PlanTier` | Raises |
| An API built with a strategy that is not `MeteredAuthorization` | Raises |
| A spec with no metered group | Raises: a plan would limit nothing |
| Two key sources on one API | Raises and names the groups |
| Key source `AUTHORIZER` with a strategy that is not the request authorizer | Raises and offers `HEADER` |
| An authenticator built from other groups than the spec | Raises |
| A method of a metered group without the key (not `OPTIONS`) | Synth fails and names the method |
| An `OPTIONS` that calls a function and carries no authorization | Synth fails (the existing guard allows only the mock preflight) |
| A key with a literal value, or a key attached to a plan of this API, in the stack | Synth fails |
| `grant_manage_keys` or `log_key_usage` with no grantee or destination | Raises |
