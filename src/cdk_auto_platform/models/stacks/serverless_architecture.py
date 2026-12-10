from dataclasses import dataclass
from enum import Enum
from typing import Union

from cdk_auto_platform.models.auth.auth_spec import AuthSpec


class ArchitectureStyle(Enum):
    """The two styles. They differ only in whether the messaging concern exists."""

    SYNCHRONOUS = "synchronous"
    EVENT_DRIVEN = "event_driven"


@dataclass(frozen=True)
class ServerlessArchitecture:
    """The declaration of a serverless platform: its style and its authentication, two independent inputs.

    The auth is an AuthSpec, which refuses every combination the auth model refuses when it is built, so a declaration
    can only hold a valid one. Intent only: the builder reads it, it creates nothing.
    """

    style: Union[ArchitectureStyle, str, None] = None
    auth: Union[AuthSpec, None] = None

    def __post_init__(self) -> None:
        valid = [s.value for s in ArchitectureStyle]
        try:
            style = ArchitectureStyle(self.style)
        except ValueError:
            raise ValueError(f"style is required and must be one of {valid}, got {self.style!r}") from None
        if not isinstance(self.auth, AuthSpec):
            raise ValueError(f"auth is required and must be an AuthSpec, got {self.auth!r}")
        object.__setattr__(self, "style", style)
