"""Snapshot helper shared by the construct tests."""

import json
import os
from pathlib import Path


SNAPSHOT_DIR = Path(__file__).parent / "snapshots"
UPDATE_ENV_VAR = "UPDATE_SNAPSHOTS"


def assert_matches_snapshot(synthesised: dict, name: str) -> None:
    """Fail when the synthesised resources differ from tests/snapshots/<name>.json.

    A construct whose synthesised output changes is a breaking change for consumers, so a
    difference must be a deliberate decision: rerun with UPDATE_SNAPSHOTS=1 and review the diff.
    """
    path = SNAPSHOT_DIR / f"{name}.json"
    actual = json.dumps(synthesised, indent=2, sort_keys=True) + "\n"
    if os.environ.get(UPDATE_ENV_VAR) == "1":
        path.write_text(actual)
        return
    if not path.exists():
        raise AssertionError(
            f"No snapshot for '{name}'. Run with {UPDATE_ENV_VAR}=1 to create {path} and review it."
        )
    assert actual == path.read_text(), (
        f"Synthesised output of '{name}' changed. If intended, it is a breaking change for consumers: "
        f"rerun with {UPDATE_ENV_VAR}=1 and review the diff."
    )
