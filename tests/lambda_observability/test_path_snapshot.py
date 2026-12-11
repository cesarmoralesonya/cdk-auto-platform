"""The 2.6.0 golden file of change add-lambda-observability-construct-path: the default layout, path metadata included."""

import json

from tests.helpers import assert_matches_snapshot
from tests.lambda_observability.path_fixtures import default_template

SNAPSHOT = "lambda_observability_2_6_0_paths"


# Requirement: The default layout is the 2.6.0 one


def test_the_default_template_equals_the_2_6_0_snapshot_path_metadata_included():
    assert_matches_snapshot(json.loads(json.dumps(default_template())), SNAPSHOT)


def test_the_snapshot_pins_every_path_of_the_construct():
    reported = {r["Metadata"]["aws:cdk:path"] for r in default_template()["Resources"].values() if "Metadata" in r}
    assert "S/Obs/Dashboard/Resource" in reported
    assert {f"S/Obs/{fn}-{kind}/Resource" for fn in ("alpha", "beta") for kind in ("Errors", "Throttles", "Duration")} <= reported
