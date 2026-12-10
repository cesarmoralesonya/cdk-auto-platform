from enum import Enum
from typing import Optional, Sequence, Union

from cdk_auto_platform.models.stacks.serverless_architecture import ServerlessArchitecture
from cdk_auto_platform.packages.dynamodb_tables.table_spec import TableSpec


class PersistenceMode(Enum):
    SINGLE = "single"
    MULTI = "multi"


class ServerlessBlueprint:
    """Intent only: how a serverless product persists data. Constructs live in the dynamodb_tables components."""

    def __init__(
        self,
        persistence_mode: Union[PersistenceMode, str, None] = None,
        tables: Sequence[TableSpec] = (),
        architecture: Optional[ServerlessArchitecture] = None,
    ):
        valid = [m.value for m in PersistenceMode]
        try:
            self.persistence_mode = PersistenceMode(persistence_mode)
        except ValueError:
            raise ValueError(
                f"persistence_mode is required and must be one of {valid}, got {persistence_mode!r}"
            ) from None
        if isinstance(tables, (str, bytes)) or not all(isinstance(t, TableSpec) for t in tables):
            raise ValueError("tables must be a sequence of TableSpec")
        names = [t.table_name for t in tables]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"duplicate table names: {dupes}")
        self.tables = tuple(tables)
        if architecture is not None and not isinstance(architecture, ServerlessArchitecture):
            raise ValueError("architecture must be a ServerlessArchitecture")
        self.architecture = architecture
