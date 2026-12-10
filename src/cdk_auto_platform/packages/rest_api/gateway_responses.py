from aws_cdk import aws_apigateway as apigw

# (id, response type, status code). Authorizer failures and throttles are answered by the gateway itself, so
# without these headers a browser shows a network error instead of 401 or 429.
_RESPONSES = (
    ("Unauthorized", apigw.ResponseType.UNAUTHORIZED, "401"),
    ("AccessDenied", apigw.ResponseType.ACCESS_DENIED, "403"),
    ("Throttled", apigw.ResponseType.THROTTLED, "429"),
    ("QuotaExceeded", apigw.ResponseType.QUOTA_EXCEEDED, "429"),
    ("Default4xx", apigw.ResponseType.DEFAULT_4_XX, None),
    ("Default5xx", apigw.ResponseType.DEFAULT_5_XX, None),
)


def add_cors_gateway_responses(api: apigw.RestApi, allow_origin: str) -> None:
    headers = {"Access-Control-Allow-Origin": f"'{allow_origin}'"}
    for response_id, response_type, status in _RESPONSES:
        api.add_gateway_response(response_id, type=response_type, response_headers=headers, status_code=status)
