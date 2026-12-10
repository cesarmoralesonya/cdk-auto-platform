"""Derive the asset exclusions of a Lambda image from its Dockerfile.

A Lambda image built with the repository root as its Docker context hashes every
file in that repository, so one edited file changes the hash of every image and
every deploy rebuilds all of them. ``lambda_context_exclusions`` reads the
``COPY`` and ``ADD`` sources of one Dockerfile and returns the patterns that keep
everything else out of the asset hash. Pass the result to ``LambdaParams.exclude``.
"""

import glob
import json
import os
import re
import shlex
from pathlib import Path
from typing import Iterable, Union

PathLike = Union[str, "os.PathLike[str]"]

_INSTRUCTION = re.compile(r"^\s*(\w+)\s*(.*)$", re.DOTALL)
_HEREDOC = re.compile(r"<<-?\s*([\"']?)([A-Za-z_][\w.-]*)\1")
_URL = re.compile(r"^(https?://|git@|git://)", re.IGNORECASE)
_GLOB_SPECIAL = re.compile(r"([\\*?\[\]{}()!])")


def lambda_context_exclusions(dockerfile: PathLike, root: PathLike) -> list[str]:
    """Return the patterns that exclude every path the Dockerfile does not name.

    ``dockerfile`` is resolved against ``root`` when it is relative. ``root`` is the
    Docker context. The Dockerfile itself always stays in the context.

    A ``COPY --from=<stage>`` source is another build stage, not the context, so it
    is ignored. ``ADD`` of a URL is ignored for the same reason. Wildcards in a
    source are expanded against ``root``.

    A Dockerfile that copies the whole context (``COPY . .``) needs every file,
    so it returns an empty list. That is intended, not an error: there is nothing
    that could be left out without breaking the build.

    Raises:
        ValueError: a source (or the Dockerfile) resolves outside ``root``, or a
            source uses a variable that cannot be resolved without building.
        FileNotFoundError: a named source does not exist under ``root``.
    """
    root_path = Path(os.path.realpath(root))
    dockerfile_path = Path(dockerfile)
    if not dockerfile_path.is_absolute():
        dockerfile_path = root_path / dockerfile_path
    dockerfile_real = Path(os.path.realpath(dockerfile_path))
    if not _is_within(dockerfile_real, root_path):
        raise ValueError(
            f"Dockerfile '{dockerfile}' resolves outside the root '{root}'"
        )

    needed: set[str] = {dockerfile_real.relative_to(root_path).as_posix()}
    whole_context = False
    for source in _context_sources(dockerfile_real.read_text()):
        resolved = _resolve_source(source, root_path)
        if resolved is None:
            whole_context = True
        else:
            needed.update(resolved)
    if whole_context:
        return []
    return _exclusions(root_path, needed)


_BIND_FROM_CONTEXT = re.compile(r"--mount=(?=[^\s]*type=bind)(?![^\s]*\bfrom=)")


def _context_sources(text: str) -> Iterable[str]:
    for instruction, arguments in _instructions(text):
        if instruction == "RUN" and _BIND_FROM_CONTEXT.search(arguments):
            yield "."  # a bind mount can read any path of the context, so the whole context is needed
            continue
        if instruction not in ("COPY", "ADD"):
            continue
        yield from _copy_sources(arguments)


def _copy_sources(arguments: str) -> Iterable[str]:
    tokens = _tokens(arguments)
    from_stage = False
    positional: list[str] = []
    for token in tokens:
        if not positional and token.startswith("--"):
            from_stage = from_stage or token.lower().startswith("--from")
        else:
            positional.append(token)
    if from_stage or len(positional) < 2:
        return
    for source in positional[:-1]:
        if source.startswith("<<") or _URL.match(source):
            continue
        yield source


def _logical_lines(text: str) -> Iterable[str]:
    pending = ""
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("#") or (not stripped and not pending):
            continue
        if stripped.endswith("\\"):
            pending += stripped[:-1] + " "
            continue
        yield (pending + stripped).strip()
        pending = ""
    if pending.strip():
        yield pending.strip()


def _instructions(text: str) -> Iterable[tuple[str, str]]:
    terminators: list[str] = []
    for logical in _logical_lines(text):
        if terminators:
            if logical == terminators[0]:
                terminators.pop(0)
            continue
        match = _INSTRUCTION.match(logical)
        if match:
            yield match.group(1).upper(), match.group(2)
        terminators = [found.group(2) for found in _HEREDOC.finditer(logical)]


def _tokens(arguments: str) -> list[str]:
    arguments = arguments.strip()
    if arguments.startswith("["):
        try:
            parsed = json.loads(arguments)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list) and all(isinstance(item, str) for item in parsed):
            return parsed
    return shlex.split(arguments)


def _resolve_source(source: str, root: Path) -> "list[str] | None":
    """Return the root relative paths a source needs, or None for the whole context."""
    if "$" in source:
        raise ValueError(
            f"Cannot derive exclusions: source '{source}' uses a variable. "
            "Pass an explicit 'exclude' instead."
        )
    relative = os.path.normpath(source.lstrip("/") or ".")
    if relative == ".":
        return None
    candidate = os.path.normpath(os.path.join(root, source.lstrip("/")))
    if (
        relative == ".."
        or relative.startswith("../")
        or not _is_within(Path(os.path.realpath(candidate)), root)
    ):
        raise ValueError(f"Source '{source}' resolves outside the root '{root}'")

    matches = sorted(
        glob.glob(glob.escape(str(root)) + os.sep + relative, include_hidden=True)
    )
    if not matches:
        raise FileNotFoundError(f"Source '{source}' not found under '{root}'")
    result = []
    for match in matches:
        if not _is_within(Path(os.path.realpath(match)), root):
            raise ValueError(f"Source '{source}' resolves outside the root '{root}'")
        result.append(Path(os.path.relpath(match, root)).as_posix())
    return result


def _exclusions(root: Path, needed: set[str]) -> list[str]:
    ancestors = {parent.as_posix() for item in needed for parent in Path(item).parents}
    ancestors.discard(".")
    exclusions: list[str] = []
    stack = [""]
    while stack:
        directory = stack.pop()
        with os.scandir(root / directory) as entries:
            names = sorted(entry.name for entry in entries)
        for name in names:
            relative = f"{directory}/{name}" if directory else name
            if relative in needed:
                continue
            if relative in ancestors:
                stack.append(relative)
            elif not any(relative.startswith(f"{item}/") for item in needed):
                exclusions.append(_GLOB_SPECIAL.sub(r"\\\1", relative))
    return sorted(exclusions)


def _is_within(path: Path, root: Path) -> bool:
    return path == root or root in path.parents
