from dataclasses import dataclass
from typing import Any, Iterable, Optional, Protocol, runtime_checkable

PROJECTIONS = ("ALL", "KEYS_ONLY", "INCLUDE")


@dataclass(frozen=True)
class GsiSpec:
    """One global secondary index. Key attributes are strings."""

    name: str
    partition_key: str
    sort_key: Optional[str] = None
    projection: str = "ALL"
    non_key_attributes: tuple[str, ...] = ()

    def __post_init__(self):
        if self.projection not in PROJECTIONS:
            raise ValueError(
                f"GSI '{self.name}': projection '{self.projection}' is not one of {PROJECTIONS}."
            )
        if (self.projection == "INCLUDE") != bool(self.non_key_attributes):
            raise ValueError(
                f"GSI '{self.name}': non_key_attributes must be given when the projection is INCLUDE, "
                "and only then."
            )


@runtime_checkable
class TableSchemaLike(Protocol):
    """What the components read from a schema; ltzvf-cross-platform's TableSchema satisfies it.

    get_all_gsis returns objects or mappings with name, partition_key, sort_key (optional),
    projection (optional, default ALL) and non_key_attributes (optional).
    """

    def get_partition_key(self) -> str: ...

    def get_sort_key(self) -> Optional[str]: ...

    def get_all_gsis(self) -> Iterable[Any]: ...


def _field(gsi: Any, name: str, default: Any = None) -> Any:
    if isinstance(gsi, dict):
        return gsi.get(name, default)
    return getattr(gsi, name, default)


def _to_gsi(gsi: Any) -> GsiSpec:
    if isinstance(gsi, GsiSpec):
        return gsi
    return GsiSpec(
        name=_field(gsi, "name"),
        partition_key=_field(gsi, "partition_key"),
        sort_key=_field(gsi, "sort_key"),
        projection=_field(gsi, "projection", "ALL") or "ALL",
        non_key_attributes=tuple(_field(gsi, "non_key_attributes", ()) or ()),
    )


@dataclass(frozen=True)
class TableSpec:
    """Explicit description of one table. The table name is the name parts joined with '-'."""

    name_parts: tuple[str, ...]
    partition_key: str
    sort_key: Optional[str] = None
    gsis: tuple[GsiSpec, ...] = ()
    ttl_attribute: Optional[str] = None
    logical_id: Optional[str] = None
    # Construct id under the caller's scope; defaults to the table name.
    construct_id: Optional[str] = None

    def __post_init__(self):
        if not self.name_parts or not all(self.name_parts):
            raise ValueError("TableSpec.name_parts must be a non empty sequence of non empty strings.")

    @property
    def table_name(self) -> str:
        return "-".join(self.name_parts)

    @classmethod
    def from_schema(
        cls,
        name_parts: tuple[str, ...],
        schema: TableSchemaLike,
        ttl_attribute: Optional[str] = None,
        logical_id: Optional[str] = None,
        construct_id: Optional[str] = None,
    ) -> "TableSpec":
        return cls(
            name_parts=tuple(name_parts),
            partition_key=schema.get_partition_key(),
            sort_key=schema.get_sort_key(),
            gsis=tuple(_to_gsi(g) for g in schema.get_all_gsis()),
            ttl_attribute=ttl_attribute,
            logical_id=logical_id,
            construct_id=construct_id,
        )
