from typing import Optional, Sequence

from constructs import Construct

from cdk_auto_platform.models.environments.app_environment import AppEnvironment
from cdk_auto_platform.packages.dynamodb_tables.dynamo_table import DynamoTable
from cdk_auto_platform.packages.dynamodb_tables.table_spec import GsiSpec, TableSpec

MODES = ("multi", "single")
_MODE_CHANGE = (
    "Changing the persistence mode is a data migration (every item moves between tables) and this library "
    "does not perform it. Keep the mode recorded in the manifest, or migrate the data yourself first."
)


def _no_duplicates(values: Sequence[str], what: str) -> None:
    dupes = sorted({v for v in values if values.count(v) > 1})
    if dupes:
        raise ValueError(f"Duplicate {what}: {dupes}. Each table needs its own.")


def MultiTable(
    scope: Construct, specs: Sequence[TableSpec], *, environment: AppEnvironment
) -> dict[str, DynamoTable]:
    """One table per spec, each created directly under scope. Returns the tables by table name."""
    _no_duplicates([s.table_name for s in specs], "table names")
    ids = [s.construct_id or s.table_name for s in specs]
    _no_duplicates(ids, "construct ids")
    return {
        s.table_name: DynamoTable(scope, cid, spec=s, environment=environment)
        for s, cid in zip(specs, ids)
    }


def merge_specs(
    name_parts: tuple[str, ...],
    specs: Sequence[TableSpec],
    *,
    ttl_attribute: Optional[str] = None,
    logical_id: Optional[str] = None,
    construct_id: Optional[str] = None,
) -> TableSpec:
    """The single table spec whose GSIs are the union of the specs' GSIs."""
    if not specs:
        raise ValueError("A single table needs at least one spec.")
    keys = {(s.partition_key, s.sort_key) for s in specs}
    if len(keys) > 1:
        raise ValueError(
            "A single table has one primary key but the specs declare different ones: "
            f"{sorted(f'{s.table_name}: {s.partition_key}/{s.sort_key}' for s in specs)}. "
            "Align the key attribute names before using single mode."
        )
    ttls = {s.ttl_attribute for s in specs if s.ttl_attribute}
    if ttl_attribute:
        ttls.add(ttl_attribute)
    if len(ttls) > 1:
        raise ValueError(
            f"A table has one TTL attribute but the specs declare {sorted(ttls)}. Use the same attribute name."
        )
    slots: dict[str, tuple[GsiSpec, str]] = {}
    for s in specs:
        for gsi in s.gsis:
            if gsi.name in slots and slots[gsi.name][0] != gsi:
                other, owner = slots[gsi.name]
                raise ValueError(
                    f"GSI slot '{gsi.name}' has two definitions in one table: {owner} declares {other} and "
                    f"{s.table_name} declares {gsi}. A slot is one index, so both must match; "
                    "move one of them to a free slot."
                )
            slots.setdefault(gsi.name, (gsi, s.table_name))
    pk, sk = next(iter(keys))
    return TableSpec(
        name_parts=tuple(name_parts),
        partition_key=pk,
        sort_key=sk,
        gsis=tuple(g for g, _ in slots.values()),
        ttl_attribute=next(iter(ttls), None),
        logical_id=logical_id,
        construct_id=construct_id,
    )


def SingleTable(
    scope: Construct,
    construct_id: str,
    name_parts: tuple[str, ...],
    specs: Sequence[TableSpec],
    *,
    environment: AppEnvironment,
    ttl_attribute: Optional[str] = None,
    logical_id: Optional[str] = None,
) -> DynamoTable:
    """One table whose GSIs are the union of the specs' GSIs."""
    merged = merge_specs(name_parts, specs, ttl_attribute=ttl_attribute, logical_id=logical_id)
    return DynamoTable(scope, construct_id, spec=merged, environment=environment)


def build_manifest(mode: str, tables: Sequence[TableSpec]) -> dict:
    """The manifest a consumer commits after the deploy: mode, table names and GSI names."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got '{mode}'.")
    return {"mode": mode, "tables": {t.table_name: {"gsis": sorted(g.name for g in t.gsis)} for t in tables}}


def check_against_manifest(tables: Sequence[TableSpec], base_manifest: Optional[dict], mode: str) -> None:
    """Raise when the specs break what is deployed.

    tables are the effective tables (the specs for multi, [merge_specs(...)] for single).
    base_manifest is the manifest as on the base ref (origin/main), never the branch copy; None
    means no deploy yet.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got '{mode}'.")
    if base_manifest is None:
        return
    if base_manifest.get("mode") != mode:
        raise ValueError(
            f"The manifest records mode '{base_manifest.get('mode')}' but '{mode}' was requested. "
            + _MODE_CHANGE
        )
    deployed = base_manifest.get("tables", {})
    for table in tables:
        if table.table_name not in deployed:
            continue  # a new table may be created with all its indexes at once
        before = set(deployed[table.table_name].get("gsis", []))
        after = {g.name for g in table.gsis}
        added, removed = sorted(after - before), sorted(before - after)
        if len(added) + len(removed) > 1:
            raise ValueError(
                f"Table '{table.table_name}' would add {added} and remove {removed} in one deploy. "
                "CloudFormation creates or deletes only one GSI per stack update, so a larger change fails "
                "mid deploy. Ship the indexes one per deploy, in successive pull requests, updating the "
                "manifest after each."
            )
