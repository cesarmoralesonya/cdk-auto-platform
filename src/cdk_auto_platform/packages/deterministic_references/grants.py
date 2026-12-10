
from aws_cdk import Stack, Token
from aws_cdk import aws_lambda as lambda_


def grant_invoke_account_scoped(
    function: lambda_.IFunction, *, permission_id: str = "ApiGatewayInvoke"
) -> lambda_.CfnPermission:
    """Let API Gateway invoke function from any API of this account and region.

    The API id is not needed, so there is no circular stack dependency. The source ARN is limited to the account
    and region of the function's stack and the principal to apigateway.amazonaws.com.
    """
    stack = Stack.of(function)
    if Token.is_unresolved(stack.account) or Token.is_unresolved(stack.region):
        raise ValueError(
            "The stack needs a concrete account and region (env=Environment(account=..., region=...)) so the invoke "
            "grant can be scoped to them. An environment agnostic stack would need a wildcard account."
        )
    source_arn = f"arn:{stack.partition}:execute-api:{stack.region}:{stack.account}:*/*/*/*"
    return lambda_.CfnPermission(
        function,
        permission_id,
        action="lambda:InvokeFunction",
        function_name=function.function_arn,
        principal="apigateway.amazonaws.com",
        source_arn=source_arn,
        source_account=stack.account,
    )
