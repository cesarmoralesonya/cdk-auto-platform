import json

from aws_cdk import aws_apigateway as apigw

# The key id identifies the caller for per caller usage. The key value, the key header and the token are never logged.
KEY_ID_FIELD = "$context.identity.apiKeyId"
_FIELDS = {
    "requestId": "$context.requestId",
    "requestTime": "$context.requestTime",
    "httpMethod": "$context.httpMethod",
    "resourcePath": "$context.resourcePath",
    "status": "$context.status",
    "responseLatency": "$context.responseLatency",
    "apiKeyId": KEY_ID_FIELD,
}


def key_usage_log_format() -> apigw.AccessLogFormat:
    """A JSON access log line with the key id, so usage and 429s can be counted per caller."""
    return apigw.AccessLogFormat.custom(json.dumps(_FIELDS))
