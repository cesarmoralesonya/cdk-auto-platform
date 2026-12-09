from enum import Enum
from typing import Sequence, Union

from cdk_auto_platform.packages.dynamodb_tables.table_spec import TableSpec


class PersistenceMode(Enum):
    SINGLE = "single"
    MULTI = "multi"


class ServerlessBlueprint:
    """Intent only: how a serverless product persists data. Constructs live in the dynamodb_tables components."""

    def __init__(
        self,
        persistence_mode: Union[PersistenceMode, str, None],
        tables: Sequence[TableSpec] = (),
    ):
        valid = [m.value for m in PersistenceMode]
        try:
            self.persistence_mode = PersistenceMode(persistence_mode)
        except ValueError:
            raise ValueError(
                f"persistence_mode is required and must be one of {valid}, got {persistence_mode!r}"
            ) from None
        self.tables = tuple(tables)
