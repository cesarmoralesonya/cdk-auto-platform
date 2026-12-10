"""The example in docs/cqrs-functions.md runs and synthesises."""

import re
from pathlib import Path

from aws_cdk.assertions import Template

DOC = Path(__file__).resolve().parents[2] / "docs" / "cqrs-functions.md"


def _example() -> str:
    return re.search(r"## Example\n\n```python\n(.*?)```", DOC.read_text(), re.S).group(1)


def test_the_documented_example_synthesises(tenant, tmp_path):
    for site in ("billing/invoices/commands", "billing/invoices/queries", "billing/reports/queries"):
        (tmp_path / "src" / site).mkdir(parents=True)
        (tmp_path / "src" / site / "handler.py").write_text("def lambda_handler(e, c):\n    return 1\n")
    # the CDK resolves relative asset paths against its own working directory, so the example gets an absolute root
    example = _example().replace('f"src/', 'f"{ROOT}/src/')
    scope = {"tenant": tenant, "ROOT": str(tmp_path)}
    exec(compile(example, str(DOC), "exec"), scope)
    template = Template.from_stack(scope["stack"])
    names = sorted(r["Properties"]["FunctionName"] for r in template.find_resources("AWS::Lambda::Function").values())
    assert names == [
        "acme-demo-dev-billing-invoices-commands",
        "acme-demo-dev-billing-invoices-queries",
        "acme-demo-dev-billing-reports-queries",
    ]
