# Serverless composition

A serverless platform is declared once on the blueprint and built by `ServerlessPlatformBuilder`. The two inputs are
independent: the **style** says whether messaging exists, the **authentication** says who may call the API. Any valid
style crosses any valid authentication, so changing one never means rewriting the other.

```python
ServerlessBlueprint("single", architecture=ServerlessArchitecture(style="event_driven", auth=auth_spec))
```

`ServerlessArchitecture(style, auth)` takes `style` of `synchronous` or `event_driven` and `auth`, an `AuthSpec`. A
missing or unknown style raises and lists the two. The `AuthSpec` refuses every combination the auth model refuses
(a meter alone, a Cognito group with no pool, a request authorizer with no decision) when it is built, so a declaration
can only hold a valid one. The `architecture` field is optional: a blueprint without it behaves exactly as before.

## What the builder does

| Step | What |
| --- | --- |
| 1 | Reads `tenant.serverless_blueprint.architecture`; raises and names `architecture` when there is none |
| 2 | Checks the authentication and its wiring (`AuthWiring`) before any resource exists |
| 3 | Creates the concerns of the style with `ServerlessStacks.build`: persistence, compute, api and observability, plus messaging **only** for `event_driven` |
| 4 | Builds the strategy the declaration needs in the api stack: the Cognito authorizer or the request authorizer, wrapped by `MeteredAuthorization` when a group is metered |
| 5 | Builds `RestApiPackage` with it and `UsagePlans` when metered |
| 6 | Calls `report_serverless_limits` on the api stack: one information annotation, the template does not change |

A refusal at any step leaves the app exactly as it was: the stacks the builder had added are removed.

It builds no function, table or queue. The consumer adds them to the returned stacks (`platform.stacks[ServerlessConcern.X]`).
A function in the compute stack reaches the API by name through `SsmArnPublisher` and `SsmArnReader`, never by export
(see `stack-pattern.md`), and the function that decides for a request authorizer is built **in the api stack** by the
`authorizer_function` factory, because the authorizer references it.

## What each mechanism needs (`AuthWiring`)

| Declared | Required | Refused if given |
| --- | --- | --- |
| `cognito` group | `cognito_identity_source`, `cognito_cache_ttl_seconds`; the pool comes from the group | `authorizer_function`, `authorizer_name` |
| `custom-authorizer` group | `authorizer_function` (a factory taking the api stack); the decision comes from the group | `cognito_identity_source`, `cognito_cache_ttl_seconds` |
| `usage-plan` on a group | `tiers` | `tiers` when no group is metered |

Nothing is ignored silently: an argument the declared mechanism does not use raises and names it. Public groups may sit
beside the protected one; list the public features in `ApiOptions.public_commands` and `public_queries`.

## What it refuses

| Situation | Result |
| --- | --- |
| No `architecture` on the blueprint, or a tenant with no blueprint | Raises and names `architecture` |
| A declaration changed after it was built (`object.__setattr__` on the frozen dataclasses): a new style, another `auth`, a group with its mechanisms removed | Validated again at build: raises before any stack, never builds a different platform or an open one |
| A stack id already taken in the app | CDK raises; the stacks the builder had added are removed |
| An authorizer function built in another stack | Refused at synth (a dependency cycle between stacks, never an export) |
| Only public groups | Raises: there is no authenticator to build, and a public route is a list on the API, not an authentication |
| Two authenticators on one API (`cognito` on one group, `custom-authorizer` on another) | Raises: this version builds one authenticator per API. Build such an API by hand with `RestApiPackage` (rule A7 allows it) |
| `custom-authorizer` groups with different decisions | Raises: one authorizer is built per API |
| Missing or unused wiring | Raises and names the argument |
| A stage name, throttle or origin missing | Raises from `RestApiPackage` and the stacks are removed |
| A feature enrolled later with no authorization | Synth fails and names the method (the aspect of `RestApiPackage`) |

## The matrix

Every cell synthesises, passes the auth aspect and creates no CloudFormation export. One parametrised test
(`tests/composition/test_matrix.py`) builds all of them from the model's `all_valid_combinations()`.

| Style x authentication | `cognito` | `custom-authorizer` | `custom-authorizer + usage-plan` |
| --- | --- | --- | --- |
| Synchronous | cell 1 | cell 2 | cell 3 |
| Event driven | cell 4 | cell 5 | cell 6 |

The test also builds the two header keyed variants (`cognito + usage-plan`, `custom-authorizer + usage-plan` with the key
in a header) under both styles, so the model growing a combination is covered the day it is added there.

### What is proved by fixture only

The synchronous plus Cognito cell (cell 1) is proved by fixture only. No real product stack of that shape is synthesised
against the library, because xtellaris, the product that would supply one, is read only by decision of the owner (Q10 of
`docs/discovery/reference-architecture-closure/01-functional.md`, decision E10 of `03-decisions.md`). The test builds the
cell from the declaration, so it shows the cell synthesises and passes the auth aspect, not that it matches a deployed
product. A consumer that adopts this cell runs its own `Infra Diff` before trusting it.

### The six cells and what each costs

Reference workload of `serverless-limits.md`: 100 million requests per month, 1,000,000 monthly active users. These are
assumptions, not measurements, and the figures were read on 2026-12-10.

| Cell | Request path per million requests | Identity per month |
| --- | --- | --- |
| 1, 4: `cognito` | $5.70: API Gateway, command function and DynamoDB; there is no authorizer function | $14,850 (Cognito Essentials, 10,000 free) |
| 2, 5: `custom-authorizer` | $5.98, of which $0.28 is the authorizer function with no cache | the sign in code you own; not priced here |
| 3, 6: `custom-authorizer + usage-plan` | $5.98; the plan carries no charge found | the sign in code you own; not priced here |

The event driven cells add a topic, queues and dead letter queues. Their cost is **not in the model and was not
verified**. The report the builder prints always assumes the authorizer function, so for a `cognito` cell it shows $5.98
where the line above says $5.70; the builder does not change the report (see the Log of the change).

## Examples

Synchronous with Cognito:

```python
from enum import Enum

from aws_cdk import App
from aws_cdk import aws_lambda as lambda_

from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from cdk_auto_platform.packages.deterministic_references.grants import grant_invoke_account_scoped
from cdk_auto_platform.packages.deterministic_references.names import ssm_parameter_name
from cdk_auto_platform.packages.deterministic_references.ssm_handoff import SsmArnPublisher, SsmArnReader

from cdk_auto_platform.models.auth import AuthMechanism, AuthSpec, RouteGroup, Throttle
from cdk_auto_platform.models.blueprints.serverless_blueprint import ServerlessBlueprint
from cdk_auto_platform.models.stacks.serverless_architecture import ServerlessArchitecture
from cdk_auto_platform.models.tenants.infrastructure_types import InfrastructureTypes
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.stacks.serverless.platform_builder import ServerlessPlatformBuilder
from cdk_auto_platform.stacks.serverless.platform_settings import ApiOptions, AuthWiring


class Product(Enum):
    SHOP = "shop"


auth = AuthSpec(groups=(
    RouteGroup(name="people", routes=("ANY /orders/*",), mechanisms=(AuthMechanism.COGNITO,), user_pool="eu-west-1_Example"),
))
tenant = TenantBase(
    company="acme", product=Product.SHOP, principal_dns="example.com",
    infrastructure_type=InfrastructureTypes.SERVERLESS, aws_account="111111111111", aws_region="eu-west-1",
    serverless_blueprint=ServerlessBlueprint("single", architecture=ServerlessArchitecture("synchronous", auth)),
).dev()

app = App()
platform = ServerlessPlatformBuilder.build(
    app, tenant,
    api=ApiOptions(stage_name="prod", stage_throttle=Throttle(100, 200), allow_origin="https://app.example.com"),
    auth=AuthWiring(cognito_identity_source="method.request.header.Authorization", cognito_cache_ttl_seconds=0),
)
# platform.stacks has persistence, compute, api and observability: no messaging stack, no queue

def enrol_orders(platform):
    """A function of the compute stack reaches the API stack by name, never by export."""
    compute, api_stack = platform.stacks[ServerlessConcern.COMPUTE], platform.stacks[ServerlessConcern.API]
    refs = {}
    for kind in ("commands", "queries"):
        fn = lambda_.Function(compute, f"Orders{kind.title()}", runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler",
                              code=lambda_.Code.from_inline("def handler(e, c): return 1"))
        grant_invoke_account_scoped(fn)
        path = ssm_parameter_name(("acme", "shop", "dev"), "fn-arn", f"orders-{kind}")
        SsmArnPublisher(compute, f"Orders{kind.title()}Arn", parameter_name=path, value=fn.function_arn)
        arn = SsmArnReader(api_stack, f"Orders{kind.title()}Arn", parameter_name=path).value
        refs[kind] = lambda_.Function.from_function_arn(api_stack, f"Orders{kind.title()}Ref", arn)
    platform.api.enrol_feature("orders", **refs)


enrol_orders(platform)
```

Event driven with a request authorizer and usage plans (the middleware shape):

```python
from aws_cdk import App
from aws_cdk import aws_lambda as lambda_

from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern
from cdk_auto_platform.packages.deterministic_references.grants import grant_invoke_account_scoped
from cdk_auto_platform.packages.deterministic_references.names import ssm_parameter_name
from cdk_auto_platform.packages.deterministic_references.ssm_handoff import SsmArnPublisher, SsmArnReader

from cdk_auto_platform.models.auth import (
    AuthMechanism, AuthSpec, CustomAuthorizerSpec, KeySource, PlanTier, QuotaPeriod, RouteGroup, Throttle,
)
from cdk_auto_platform.models.blueprints.serverless_blueprint import ServerlessBlueprint
from cdk_auto_platform.models.stacks.serverless_architecture import ServerlessArchitecture
from cdk_auto_platform.models.tenants.infrastructure_types import InfrastructureTypes
from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.stacks.serverless.platform_builder import ServerlessPlatformBuilder
from cdk_auto_platform.stacks.serverless.platform_settings import ApiOptions, AuthWiring

decision = CustomAuthorizerSpec(cache_ttl_seconds=300, fail_mode="closed", identity_sources=("method.request.header.Authorization",))
auth = AuthSpec(groups=(
    RouteGroup(
        name="partners", routes=("ANY /orders/*",),
        mechanisms=(AuthMechanism.CUSTOM_AUTHORIZER, AuthMechanism.USAGE_PLAN),
        key_source=KeySource.AUTHORIZER, authorizer=decision,
    ),
))


def authorizer_function(stack):
    """Built in the api stack: the authorizer references it."""
    return lambda_.Function(stack, "AuthFn", runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler", code=lambda_.Code.from_inline("def handler(e, c): return 1"))


tenant = TenantBase(
    company="acme", product=Product.SHOP, principal_dns="example.com",
    infrastructure_type=InfrastructureTypes.SERVERLESS, aws_account="111111111111", aws_region="eu-west-1",
    serverless_blueprint=ServerlessBlueprint("single", architecture=ServerlessArchitecture("event_driven", auth)),
).dev()

app = App()
platform = ServerlessPlatformBuilder.build(
    app, tenant,
    api=ApiOptions(stage_name="prod", stage_throttle=Throttle(100, 200), allow_origin="https://app.example.com"),
    auth=AuthWiring(
        authorizer_function=authorizer_function,
        tiers=(PlanTier(name="gold", rate_limit=50, burst_limit=100, quota_limit=100000, quota_period=QuotaPeriod.MONTH),),
    ),
)
# platform.stacks also has the messaging stack: add DomainEvents to it. platform.usage_plans holds the plans;
# keys are issued at runtime with platform.usage_plans.grant_manage_keys(role).

def enrol_orders(platform):
    """A function of the compute stack reaches the API stack by name, never by export."""
    compute, api_stack = platform.stacks[ServerlessConcern.COMPUTE], platform.stacks[ServerlessConcern.API]
    refs = {}
    for kind in ("commands", "queries"):
        fn = lambda_.Function(compute, f"Orders{kind.title()}", runtime=lambda_.Runtime.PYTHON_3_12, handler="index.handler",
                              code=lambda_.Code.from_inline("def handler(e, c): return 1"))
        grant_invoke_account_scoped(fn)
        path = ssm_parameter_name(("acme", "shop", "dev"), "fn-arn", f"orders-{kind}")
        SsmArnPublisher(compute, f"Orders{kind.title()}Arn", parameter_name=path, value=fn.function_arn)
        arn = SsmArnReader(api_stack, f"Orders{kind.title()}Arn", parameter_name=path).value
        refs[kind] = lambda_.Function.from_function_arn(api_stack, f"Orders{kind.title()}Ref", arn)
    platform.api.enrol_feature("orders", **refs)


enrol_orders(platform)
```

Both examples are run by `tests/composition/test_documented_examples.py`.

## Grants

The builder adds no IAM resource of its own: a test pins that the api stack of every cell has no policy and only the role
of the authorizer function the consumer's factory built. The grants that exist belong to the pieces it composes and keep
their own check commands: the invoke permission of each enrolled function (`rest-api.md`), the authorizer invoke
permission (`lambda-authorizer.md`) and the key management grant (`usage-plans.md`). Those commands were written by their
own changes and were not run in the session that wrote the builder.

## Keeping logical ids

Adopting the builder must not change a deployed stack. `ServerlessStacks.build` takes `stack_ids` and `stack_types`, and
`ApiOptions` carries `api_logical_id`, `stage_logical_id`, `authorizer_logical_id` and the construct ids of the API and of
the plans. Compare `cdk diff` before deploying an adoption.

## Not covered

Tables, functions, queues and consumers (the consumer adds them to the stacks), two authentication planes on one API,
IAM and mTLS authentication (out of scope of the auth model), and the ECS blueprint.
