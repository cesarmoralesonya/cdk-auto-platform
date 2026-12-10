from pathlib import Path

import pytest
from aws_cdk import FileSystem, IgnoreMode

from cdk_auto_platform.modules.custom_lambda.build_context import (
    lambda_context_exclusions,
)

PACKAGE_DIR = Path(__file__).parents[2] / "src" / "cdk_auto_platform"


def make_repo(tmp_path: Path, dockerfile: str) -> Path:
    files = {
        "fn_a/Dockerfile": dockerfile,
        "fn_a/handler.py": "a = 1\n",
        "shared/lib.py": "lib = 1\n",
        "shared/data/one.txt": "one\n",
        "shared/data/two.txt": "two\n",
        "other/thing.py": "x = 1\n",
        "README.md": "readme\n",
        "node_modules/pkg/index.js": "js\n",
        "docs/top.md": "top\n",
        "shared/docs/guide.md": "guide\n",
        "shared/README.md": "shared readme\n",
    }
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return tmp_path


def asset_hash(root: Path, exclusions) -> str:
    # DOCKER mode is what Code.from_asset_image uses, the only consumer of these exclusions.
    return FileSystem.fingerprint(str(root), exclude=list(exclusions), ignore_mode=IgnoreMode.DOCKER)


BASIC = "FROM python:3.12\nCOPY fn_a/handler.py /app/\nCOPY shared /app/shared\n"


def test_unrelated_file_does_not_change_the_hash(tmp_path):
    root = make_repo(tmp_path, BASIC)
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    before = asset_hash(root, exclusions)

    (root / "other/thing.py").write_text("x = 2  # a longer line so size differs\n")
    (root / "README.md").write_text("changed\n")
    (root / "node_modules/pkg/index.js").write_text("changed\n")
    (root / "brand_new.txt").write_text("new\n")

    # Exclusions are derived again at every synth, so a new file is seen then.
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    assert asset_hash(root, exclusions) == before


@pytest.mark.parametrize(
    "changed",
    ["fn_a/handler.py", "shared/lib.py", "shared/data/two.txt", "fn_a/Dockerfile"],
)
def test_source_change_changes_the_hash(tmp_path, changed):
    root = make_repo(tmp_path, BASIC)
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    before = asset_hash(root, exclusions)

    with (root / changed).open("a") as handle:
        handle.write("\n# edited\n")

    assert asset_hash(root, exclusions) != before


def test_unrelated_file_changes_the_hash_without_exclusions(tmp_path):
    root = make_repo(tmp_path, BASIC)
    before = asset_hash(root, [])
    (root / "other/thing.py").write_text("x = 2  # a longer line so size differs\n")
    assert asset_hash(root, []) != before


def test_every_named_source_stays_included(tmp_path):
    root = make_repo(tmp_path, BASIC)
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    assert "other" in exclusions
    assert "README.md" in exclusions
    for needed in (
        "fn_a",
        "fn_a/Dockerfile",
        "fn_a/handler.py",
        "shared",
        "shared/lib.py",
    ):
        assert needed not in exclusions


def test_multi_stage_from_source_is_not_a_context_need(tmp_path):
    dockerfile = (
        "FROM python:3.12 AS build\n"
        "COPY shared /src\n"
        "FROM python:3.12\n"
        "COPY --from=build /src/out /app\n"
        "COPY --from=0 /etc/x /x\n"
        "COPY --chown=1000:1000 fn_a/handler.py /app/\n"
    )
    root = make_repo(tmp_path, dockerfile)
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    assert "other" in exclusions
    assert "shared" not in exclusions
    assert "fn_a/handler.py" not in exclusions


def test_wildcard_sources(tmp_path):
    root = make_repo(tmp_path, "FROM x\nCOPY shared/data/*.txt /d/\n")
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    assert "shared/lib.py" in exclusions
    assert "shared/data/one.txt" not in exclusions
    assert "shared/data/two.txt" not in exclusions


def test_continuations_comments_json_form_and_add(tmp_path):
    dockerfile = (
        "FROM x\n"
        "# COPY other /nope\n"
        'COPY ["fn_a/handler.py", "/app/"]\n'
        "ADD shared/lib.py \\\n    /app/\n"
        "ADD https://example.com/file.tgz /tmp/\n"
    )
    root = make_repo(tmp_path, dockerfile)
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    assert "other" in exclusions
    assert "shared/lib.py" not in exclusions
    assert "fn_a/handler.py" not in exclusions
    assert "shared/data" in exclusions


def test_heredoc_body_is_not_parsed(tmp_path):
    dockerfile = (
        "FROM x\nRUN <<EOF\nCOPY other /nope\nEOF\nCOPY fn_a/handler.py /app/\n"
    )
    root = make_repo(tmp_path, dockerfile)
    assert "other" in lambda_context_exclusions("fn_a/Dockerfile", root)


def test_parent_path_is_refused_and_named(tmp_path):
    root = make_repo(tmp_path / "repo", "FROM x\nCOPY ../secrets /x\n")
    with pytest.raises(ValueError, match=r"\.\./secrets"):
        lambda_context_exclusions("fn_a/Dockerfile", root)


def test_absolute_escape_through_normalisation_is_refused(tmp_path):
    root = make_repo(tmp_path / "repo", "FROM x\nCOPY shared/../../etc /x\n")
    with pytest.raises(ValueError, match="etc"):
        lambda_context_exclusions("fn_a/Dockerfile", root)


def test_symlink_leaving_the_root_is_refused(tmp_path):
    root = make_repo(tmp_path / "repo", "FROM x\nCOPY link /x\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "link").symlink_to(outside)
    with pytest.raises(ValueError, match="link"):
        lambda_context_exclusions("fn_a/Dockerfile", root)


def test_missing_source_raises_naming_the_file(tmp_path):
    root = make_repo(tmp_path, "FROM x\nCOPY nowhere/file.py /x\n")
    with pytest.raises(FileNotFoundError, match="nowhere/file.py"):
        lambda_context_exclusions("fn_a/Dockerfile", root)


def test_unresolvable_variable_source_raises(tmp_path):
    root = make_repo(tmp_path, "FROM x\nARG SRC\nCOPY $SRC /x\n")
    with pytest.raises(ValueError, match=r"\$SRC"):
        lambda_context_exclusions("fn_a/Dockerfile", root)


@pytest.mark.parametrize("source", [".", "./", "/"])
def test_whole_context_copy_returns_no_exclusions(tmp_path, source):
    root = make_repo(tmp_path, f"FROM x\nCOPY {source} .\n")
    assert lambda_context_exclusions("fn_a/Dockerfile", root) == []


def test_dockerfile_outside_the_root_is_refused(tmp_path):
    root = make_repo(tmp_path / "repo", BASIC)
    outside = tmp_path / "Dockerfile"
    outside.write_text(BASIC)
    with pytest.raises(ValueError, match="Dockerfile"):
        lambda_context_exclusions(outside, root)


def test_special_characters_in_names_are_escaped(tmp_path):
    root = make_repo(tmp_path, BASIC)
    (root / "!odd[1].txt").write_text("odd\n")
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    assert "\\!odd\\[1\\].txt" in exclusions
    before = asset_hash(root, exclusions)
    (root / "!odd[1].txt").write_text("changed\n")
    assert asset_hash(root, exclusions) == before


def test_package_carries_no_product_string():
    forbidden = ("iden-q", "iden_q", "idenq", "xtellaris")
    offenders = [
        str(path.relative_to(PACKAGE_DIR))
        for path in PACKAGE_DIR.rglob("build_context.py")
        if any(word in path.read_text().lower() for word in forbidden)
    ]
    assert offenders == []
    assert list(PACKAGE_DIR.rglob("build_context.py")), "module not found"


def test_a_name_repeated_at_two_depths_keeps_the_nested_needed_copy(tmp_path):
    root = make_repo(tmp_path, BASIC)
    exclusions = lambda_context_exclusions("fn_a/Dockerfile", root)
    before = asset_hash(root, exclusions)
    (root / "shared/docs/guide.md").write_text("changed\n")
    assert asset_hash(root, exclusions) != before
    (root / "shared/docs/guide.md").write_text("guide\n")
    (root / "docs/top.md").write_text("changed\n")
    assert asset_hash(root, exclusions) == before  # the unneeded top level docs stays excluded


@pytest.mark.parametrize(
    "run",
    [
        "RUN --mount=type=bind,target=/ctx cp -r /ctx/shared /app/shared",
        "RUN --mount=target=/ctx,type=bind cp -r /ctx/shared /app/shared",
    ],
)
def test_a_bind_mount_of_the_context_needs_the_whole_context(tmp_path, run):
    root = make_repo(tmp_path, f"FROM python:3.12\nCOPY fn_a/handler.py /app/\n{run}\n")
    assert lambda_context_exclusions("fn_a/Dockerfile", root) == []


def test_a_bind_mount_from_another_stage_or_a_cache_mount_is_not_a_context_need(tmp_path):
    dockerfile = (
        "FROM python:3.12\nCOPY fn_a/handler.py /app/\n"
        "RUN --mount=type=bind,from=build,target=/b cp /b/x /app/\n"
        "RUN --mount=type=cache,target=/root/.cache pip install x\n"
    )
    root = make_repo(tmp_path, dockerfile)
    assert "other" in lambda_context_exclusions("fn_a/Dockerfile", root)


def test_a_wildcard_matching_a_symlink_that_leaves_the_root_is_refused(tmp_path):
    root = make_repo(tmp_path / "repo", "FROM x\nCOPY lin* /x\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "link").symlink_to(outside)
    with pytest.raises(ValueError, match="outside the root"):
        lambda_context_exclusions("fn_a/Dockerfile", root)
