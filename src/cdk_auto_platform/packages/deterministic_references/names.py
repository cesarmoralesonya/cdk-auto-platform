import re
from typing import Optional, Sequence, Union

DEFAULT_MAX_LENGTH = 64  # the Lambda function name limit, the strictest of the common services
DEFAULT_ALLOWED = r"[A-Za-z0-9_.-]+"
SSM_MAX_LENGTH = 1011  # the SSM parameter name limit including the leading slash
_SSM_ALLOWED = r"[A-Za-z0-9_.-]+"

Parts = Union[str, Sequence[str]]


def _as_tuple(parts: Parts) -> tuple[str, ...]:
    return (parts,) if isinstance(parts, str) else tuple(parts)


def _checked(parts: Sequence[str], allowed: str, what: str) -> None:
    pattern = re.compile(allowed)
    for part in parts:
        if not isinstance(part, str) or not part:
            raise ValueError(f"The {what} parts must be non empty strings but got {part!r}: no part may be empty.")
        if not pattern.fullmatch(part):
            raise ValueError(
                f"The {what} part '{part}' contains a character the service refuses (allowed: {allowed}). "
                "Remove or replace it."
            )


def deterministic_name(
    tenant: Parts,
    kind: str,
    *parts: str,
    prefix: Optional[str] = None,
    separator: str = "-",
    max_length: int = DEFAULT_MAX_LENGTH,
    allowed: str = DEFAULT_ALLOWED,
) -> str:
    """The same name for the same input, built as prefix, tenant parts, kind, then parts, joined by separator.

    prefix is a parameter so a consumer with deployed names passes its own and adopting this never renames a
    resource. Raises when a part is empty, a part has a character outside allowed, or the name is longer than
    max_length, or the separator is not one allowed character, so the failure is at synth and not at deploy.
    Parts that contain the separator can build one name from different inputs ('a-b','c' and 'a','b-c'): keep
    the separator out of the parts when two inputs must never share a physical name.
    """
    tenant_parts = _as_tuple(tenant)
    if not tenant_parts:
        raise ValueError("The tenant parts are empty: pass at least one part, for example the company name.")
    pieces = ((prefix,) if prefix is not None else ()) + tenant_parts + (kind,) + tuple(parts)
    _checked(pieces, allowed, "name")
    if not isinstance(separator, str) or len(separator) != 1 or not re.fullmatch(allowed, separator):
        raise ValueError(f"The separator {separator!r} must be one character the service accepts (allowed: {allowed}).")
    name = separator.join(pieces)
    if len(name) > max_length:
        raise ValueError(
            f"The name '{name}' is {len(name)} characters but the limit is {max_length}. "
            "Shorten a part or pass a larger max_length if the service allows it."
        )
    return name


def ssm_parameter_name(tenant: Parts, kind: str, *parts: str, prefix: Optional[str] = None) -> str:
    """A deterministic SSM parameter path: a leading slash and the pieces joined by slashes."""
    tenant_parts = _as_tuple(tenant)
    if not tenant_parts:
        raise ValueError("The tenant parts are empty: pass at least one part, for example the company name.")
    pieces = ((prefix,) if prefix is not None else ()) + tenant_parts + (kind,) + tuple(parts)
    _checked(pieces, _SSM_ALLOWED, "parameter name")
    name = "/" + "/".join(pieces)
    if len(name) > SSM_MAX_LENGTH:
        raise ValueError(f"The parameter name is {len(name)} characters but the limit is {SSM_MAX_LENGTH}.")
    return name
