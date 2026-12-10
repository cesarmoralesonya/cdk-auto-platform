from aws_cdk import Stack, Token
from aws_cdk import aws_lambda as lambda_

_PRINCIPAL = "apigateway.amazonaws.com"


def _grant(function: lambda_.IFunction, permission_id: str, resource: str) -> lambda_.CfnPermission:
    stack = Stack.of(function)
    if any(map(Token.is_unresolved, (stack.account, stack.region))):
        raise ValueError(
            "The stack needs a concrete account and region (env=Environment(account=..., region=...)) so the invoke "
            "grant can be scoped to them. An environment agnostic stack would need a wildcard account."
        )
    return lambda_.CfnPermission(
        function,
        permission_id,
        action="lambda:InvokeFunction",
        function_name=function.function_arn,
        principal=_PRINCIPAL,
        source_arn=f"arn:{stack.partition}:execute-api:{stack.region}:{stack.account}:{resource}",
        source_account=stack.account,
    )


def grant_invoke_account_scoped(
    function: lambda_.IFunction, *, permission_id: str = "ApiGatewayInvoke"
) -> lambda_.CfnPermission:
    """Let API Gateway invoke function from any API of this account and region.

    The API id is not needed, so there is no circular stack dependency. The source ARN is limited to the account
    and region of the function's stack and the principal to apigateway.amazonaws.com. This is the integration form
    (api-id/stage/method/path); it does NOT match a REQUEST authorizer invoke, use
    grant_authorizer_invoke_account_scoped for that.
    """
    return _grant(function, permission_id, "*/*/*/*")


def grant_authorizer_invoke_account_scoped(
    function: lambda_.IFunction, *, permission_id: str = "ApiGatewayAuthorizerInvoke"
) -> lambda_.CfnPermission:
    """Let API Gateway invoke function as a REQUEST authorizer of any API of this account and region.

    API Gateway invokes an authorizer with the source ARN arn:{partition}:execute-api:{region}:{account}:
    {api-id}/authorizers/{authorizer-id}, which the integration form `*/*/*/*` does not match. The source ARN here is
    `*/authorizers/*` within the account and region of the function's stack. `*` crosses slashes in ArnLike, so it
    also matches an integration ARN such as `a1/prod/GET/authorizers/x` when the same function is an integration
    target on a path containing `authorizers`. The default permission id differs from
    grant_invoke_account_scoped so both can sit on one function.
    """
    return _grant(function, permission_id, "*/authorizers/*")
