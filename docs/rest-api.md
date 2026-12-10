# REST API package

`cdk_auto_platform.packages.rest_api.RestApiPackage` builds one API Gateway REST API with a stage, required throttles,
CORS headers on gateway errors and per feature proxy routes. It owns no authentication mechanism: authorization is a
strategy the caller passes, and the package refuses to build without one.

## Usage

```python
api = RestApiPackage(
    stack, "Rest",
    stage_name="prod",
    stage_throttle=Throttle(rate_limit=..., burst_limit=...),   # required, no default
    authorization=strategy,                                      # required, a RouteAuthorization
    allow_origin="https://app.example.com",                      # required, the origin of the gateway error responses
    public_queries=["catalog"],                                  # feature lists, explicit; the rest is protected
    route_throttles={"POST /orders/commands/{proxy+}": Throttle(...)},
    api_logical_id="...", stage_logical_id="...", authorizer_logical_id="...",   # keep ids already deployed
)
api.enrol_feature("orders", commands=orders_command_fn, queries=orders_query_fn)
```

Each enrolled feature gets `/<feature>/commands/{proxy+}` (POST) and `/<feature>/queries/{proxy+}` (GET), each with a
proxy integration to the function given for that side.

## What it refuses

| Situation | Result |
| --- | --- |
| No `authorization`, or an object that is not a `RouteAuthorization` | Construction raises: an API with no authorization is refused |
| `stage_name`, `stage_throttle` or `allow_origin` missing | Construction raises and names the argument |
| A feature in no public list | Enrolled behind the authorization; the route group of the `AuthSpec` must cover it (A2) |
| A route that is public in the `AuthSpec` but in no public list, or listed public but protected in the `AuthSpec` | Raises and names the route: the two declarations must agree |
| A method with no authorization that is not in the public lists | Synth fails and names the method |
| A public list or a route throttle that names something never enrolled | Synth fails and names the entry |

The only open method allowed without being listed is a CORS preflight `OPTIONS` that is a mock integration (it calls nothing).

## The authorization strategy

`RouteAuthorization` has `auth_spec` (an `AuthSpec`), `authorizer` (the API Gateway authorizer it builds, or `None`)
and `method_options(group)` (what every method of a route group carries). The package asks the strategy for every
protected method. Cognito, the request authorizer and usage plans are strategies added by their own changes.

## Logical ids

`api_logical_id`, `stage_logical_id` and `authorizer_logical_id` override the CloudFormation logical id of the API, the
stage and the authorizer, so an adopter keeps the ids it deployed and the diff stays empty. The deployment resource
keeps the CDK id, which changes with its content on every deploy by design.

## Alarms

`alarms=ApiAlarms(server_error_threshold, client_error_threshold, evaluation_periods, topic=None)` adds a `5XXError`
and a `4XXError` alarm on the stage. Every number is yours. REST APIs publish no separate 429 metric: throttled requests are counted
inside `4XXError`, so the client error alarm is the one that sees throttling, together with every other 4xx.

## Limits to design for

| Limit | Value | Source |
| --- | --- | --- |
| Integration timeout, Regional REST API | 50 ms to 29 seconds; raising it may reduce the Region throttle quota. An operation longer than 29 seconds must be asynchronous | [REST API quotas](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-execution-service-limits-table.html) |
| Payload | 10 MB, not adjustable | [API Gateway quotas](https://docs.aws.amazon.com/general/latest/gr/apigateway.html) |
| Account throttle per Region | 10,000 requests per second steady with a burst of 5,000; the rate is adjustable, the burst is not. Some newer Regions start lower, at 2,500 and 1,250, so check the Region before choosing a stage throttle | [API Gateway quotas](https://docs.aws.amazon.com/general/latest/gr/apigateway.html) |

The figures are those read for `docs/discovery/composable-reference-architectures/02-nonfunctional.md` on 2026-12-10. The stage and route throttles you pass cannot raise the account limit: the lowest one applies.

## Grants and how to check them

The package adds one grant per enrolled function and side: a Lambda resource policy statement that lets API Gateway
invoke the function (`lambda:InvokeFunction`, principal `apigateway.amazonaws.com`, source ARN of that method and stage
only), plus one for the console test invoke. It adds no IAM role: the account wide API Gateway log role is not created.

The owner runs these checks after a deploy. They were not run when this package was written. Replace the angle brackets.

```bash
# Allowed: the policy holds one API Gateway statement for the method, with the exact source ARN
aws lambda get-policy --function-name <function> --query Policy --output text \
  | jq '.Statement[] | select(.Principal.Service == "apigateway.amazonaws.com") | {Action, Condition}'

# Denied: an unrelated principal gets implicitDeny on the same function (expected EvalDecision: implicitDeny)
aws iam simulate-custom-policy --policy-input-list '{"Version":"2012-10-17","Statement":[]}' \
  --action-names lambda:InvokeFunction --resource-arns <function-arn> \
  --caller-arn arn:aws:iam::<account>:role/<unrelated-role> \
  --resource-policy "$(aws lambda get-policy --function-name <function> --query Policy --output text)" \
  --query 'EvaluationResults[].EvalDecision'
```
