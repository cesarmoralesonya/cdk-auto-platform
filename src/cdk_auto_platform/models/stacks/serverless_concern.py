from enum import Enum


class ServerlessConcern(Enum):
    """The five concerns a serverless platform is split into, one stack each."""

    PERSISTENCE = "persistence"
    MESSAGING = "messaging"
    COMPUTE = "compute"
    API = "api"
    OBSERVABILITY = "observability"

    @classmethod
    def parse(cls, value) -> "ServerlessConcern":
        """Accept a member or its name; raise listing the valid names for anything else."""
        if isinstance(value, cls):
            return value
        try:
            return cls(value)
        except ValueError:
            valid = [c.value for c in cls]
            raise ValueError(f"Unknown serverless concern {value!r}. Valid concerns: {valid}.") from None
