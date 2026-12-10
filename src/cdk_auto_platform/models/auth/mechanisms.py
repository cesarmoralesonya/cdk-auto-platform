from enum import Enum

MAX_AUTHORIZER_CACHE_TTL_SECONDS = 3600

# A9: CORS preflight carries no credentials, so it is the only method allowed to be keyless inside a metered group.
PREFLIGHT_METHOD = "OPTIONS"

AUTHENTICATORS_TEXT = "cognito, custom-authorizer or public"


class AuthMechanism(Enum):
    COGNITO = "cognito"
    CUSTOM_AUTHORIZER = "custom-authorizer"
    USAGE_PLAN = "usage-plan"


class KeySource(Enum):
    HEADER = "header"
    AUTHORIZER = "authorizer"


class FailMode(Enum):
    CLOSED = "closed"
    OPEN = "open"
