# Cognito authorizer

`cdk_auto_platform.modules.cognito_authorizer.CognitoAuthorizerPug` is the managed user pool authorizer as a
`RouteAuthorization` strategy for `RestApiPackage`. It refuses to exist without a user pool: there is no skip, no
warning and no open fallback.

## Usage

```python
from cdk_auto_platform.modules.cognito_authorizer import CognitoAuthorizerParams, CognitoAuthorizerPug

spec = AuthSpec(groups=(
    RouteGroup(name="people", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.COGNITO,), user_pool=pool),
    RouteGroup(name="open", routes=("GET /catalog/*",), public=True),
))
authorization = CognitoAuthorizerPug(stack, CognitoAuthorizerParams(
    auth_spec=spec,
    user_pool=pool,                                          # a UserPool construct or a non-empty pool id
    identity_source="method.request.header.Authorization",   # required, it is the cache key
    cache_ttl_seconds=0,                                     # required, 0 to 3600
    authorizer_logical_id="...",                             # optional, keeps an id already deployed
))
RestApiPackage(stack, "Rest", stage_name="prod", stage_throttle=..., allow_origin=..., authorization=authorization,
               public_queries=["catalog"])
```

## What it refuses

| Situation | Result |
| --- | --- |
| `user_pool` missing, `None`, empty, blank, padded with whitespace or not a pool | Construction raises, names `user_pool` and shows the call |
| `cache_ttl_seconds` missing, not an integer, below 0 or above 3,600 | Raises and quotes the maximum |
| `identity_source` missing or blank | Raises |
| A protected route group that is not `cognito`, or is metered with a usage plan | Raises and names the group |
| A route group that declares a different pool than the one bound here (two ids, or two different constructs) | Raises: a token from a pool the group did not name must not pass |
| An `AuthSpec` with no protected group | Raises: it would build an authorizer nothing references |

An id compared with a construct cannot be compared at synth, so that pair is accepted. Roles, scopes and tenant checks are
runtime code of the consumer; the strategy sets no default role, no scope and no environment bypass.

## Public routes

A public route group gets no authorizer (`AuthorizationType.NONE`), and only when the route is also in the public lists of
`RestApiPackage`. The lists are an explicit allowlist: a feature absent from them stays behind the authorizer, so a
public feature never changes the authenticated proxy of another.

## Notices

The only notice is a CDK annotation (an info on the authorizer when the cache TTL is above 0): a cached allow outlives a
revoked or expired session by up to the TTL. Nothing is printed.

## Cost

Cognito is the dominant line of an authenticated API. With Cognito Essentials at 1,000,000 monthly active users the bill
is (1,000,000 minus the 10,000 free) times $0.015, **$14,850 per month**, and Plus is $20,000, against $598 for the whole
request path at 100 million requests per month. A custom authorizer costs about $28 per month at the same volume and
leaves sign in, recovery and MFA to build.
Sources: [Cognito pricing](https://aws.amazon.com/cognito/pricing/) and the cost model in
`docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The Lite tier price
breakpoints were ambiguous on the page and are not used.

## Cache TTL

The authorizer result cache has a default of 300 seconds and a maximum of 3,600 seconds that cannot be raised; 0 disables
it ([API Gateway authorizers](https://docs.aws.amazon.com/apigateway/latest/developerguide/configure-api-gateway-lambda-authorization-with-console.html)).
The TTL has no default here because a cached allow outlives a revocation by that time.

## Not verified

- Cognito token lifetime defaults (access, ID and refresh tokens): not verified, so the strategy states no figure. Read the
  live Cognito documentation before promising a revocation delay.
- Whether the Cognito authorizer cache applies the same 3,600 second limit as the Lambda authorizer page states: the
  source above describes Lambda authorizers.
- The per API authorizer quota: not verified.
- Behaviour on a live API (a request without a token is refused with 401 by the gateway) needs an AWS account and was not run.
