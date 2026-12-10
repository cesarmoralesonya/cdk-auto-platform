import pathlib

import pytest

import cdk_auto_platform.models.auth as auth_pkg

FORBIDDEN = ("xtellaris", "iden-q", "idenq", "iden_q")


def find_product_strings(directory: pathlib.Path):
    hits = []
    for path in directory.rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        hits.extend((path.name, word) for word in FORBIDDEN if word in text)
    return hits


def test_package_carries_no_product_string():
    assert find_product_strings(pathlib.Path(auth_pkg.__file__).parent) == []


@pytest.mark.parametrize("word", FORBIDDEN)
def test_guard_fails_when_a_product_name_is_planted(tmp_path, word):
    (tmp_path / "planted.py").write_text(f"NAME = '{word.upper()}'\n", encoding="utf-8")
    assert find_product_strings(tmp_path) == [("planted.py", word)]


def test_auth_model_doc_names_each_rule_once():
    doc = (pathlib.Path(__file__).parents[3] / "docs" / "auth-model.md").read_text(encoding="utf-8")
    for rule in (f"A{n}" for n in range(1, 10)):
        assert doc.count(f"| {rule} |") == 1, rule
