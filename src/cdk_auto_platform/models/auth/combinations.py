from typing import Any, Tuple

from cdk_auto_platform.models.auth.authorizer import CustomAuthorizerSpec
from cdk_auto_platform.models.auth.mechanisms import AuthMechanism, KeySource
from cdk_auto_platform.models.auth.route_group import RouteGroup


def all_valid_combinations(user_pool: Any, authorizer: CustomAuthorizerSpec) -> Tuple[RouteGroup, ...]:
    """Every valid pair of authenticator and meter, one route group each.

    The pool and authorizer are parameters: the model owns no names and no defaults.
    """
    plan = AuthMechanism.USAGE_PLAN
    specs = [
        ("cognito", (AuthMechanism.COGNITO,), False, None),
        ("cognito+usage-plan-header", (AuthMechanism.COGNITO, plan), False, KeySource.HEADER),
        ("custom-authorizer", (AuthMechanism.CUSTOM_AUTHORIZER,), False, None),
        ("custom-authorizer+usage-plan-header", (AuthMechanism.CUSTOM_AUTHORIZER, plan), False, KeySource.HEADER),
        ("custom-authorizer+usage-plan-authorizer", (AuthMechanism.CUSTOM_AUTHORIZER, plan), False, KeySource.AUTHORIZER),
        ("public", (), False, None),
        ("public+usage-plan-header", (plan,), True, KeySource.HEADER),
    ]
    groups = []
    for name, mechanisms, abuse, source in specs:
        public = name.startswith("public")
        groups.append(
            RouteGroup(
                name=name,
                routes=("GET /example",),
                mechanisms=mechanisms,
                public=public,
                key_source=source,
                abuse_protection=abuse,
                user_pool=user_pool if AuthMechanism.COGNITO in mechanisms else None,
                authorizer=authorizer if AuthMechanism.CUSTOM_AUTHORIZER in mechanisms else None,
            )
        )
    return tuple(groups)
