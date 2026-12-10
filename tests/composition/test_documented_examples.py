"""The examples of docs/serverless-composition.md run and synthesise."""
import re
from pathlib import Path

import pytest
from aws_cdk.assertions import Template

from cdk_auto_platform.models.stacks.serverless_concern import ServerlessConcern

DOC = Path(__file__).resolve().parents[2] / "docs" / "serverless-composition.md"


def _examples() -> list:
    section = DOC.read_text().split("## Examples", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"```python\n(.*?)```", section, re.S)


def _run(example: str, shared: dict) -> dict:
    scope = dict(shared)
    exec(compile(example, str(DOC), "exec"), scope)
    return scope


def test_the_doc_has_one_example_per_style():
    assert len(_examples()) == 2


def test_the_synchronous_example_synthesises_with_no_messaging():
    scope = _run(_examples()[0], {})
    stacks = scope["platform"].stacks
    assert ServerlessConcern.MESSAGING not in stacks
    for stack in stacks.values():
        Template.from_stack(stack)


def test_the_event_driven_example_synthesises_with_messaging_and_plans():
    first = _run(_examples()[0], {})
    scope = _run(_examples()[1], {"Product": first["Product"]})
    platform = scope["platform"]
    assert ServerlessConcern.MESSAGING in platform.stacks and platform.usage_plans is not None
    plans = Template.from_stack(platform.stacks[ServerlessConcern.API]).find_resources("AWS::ApiGateway::UsagePlan")
    assert len(plans) == 1
