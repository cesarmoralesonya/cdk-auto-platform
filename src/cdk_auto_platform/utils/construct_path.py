"""The hand built construct path shared by the constructs that offer ``construct_path="hand_built"``.

``Metadata.aws:cdk:path`` of every resource a construct owns normally starts with the construct's own id. A product
that built the same resources directly in its stack reports the path without that level, so a template diff shows one
difference per resource. ``HandBuiltPaths`` rewrites the path to the one the resources would report in the caller's
scope, and ``PathCollisionValidation`` fails synth when that path is already reported or owned by something else.
Neither changes a logical id or a property: CloudFormation ignores ``Metadata``.
"""

from typing import Optional

import jsii
from aws_cdk import CfnResource, IAspect
from constructs import Construct, IConstruct, IValidation

PATH_METADATA_KEY = "aws:cdk:path"


def coerce_enum(owner_name: str, enum_type, argument: str, value: object, hint: str):
    """The member of ``enum_type`` that ``value`` names, given as the member or its string; otherwise ValueError."""
    valid = ", ".join(repr(m.value) for m in enum_type)
    raw = getattr(value, "value", value)
    if isinstance(raw, str):
        try:
            return enum_type(raw)
        except ValueError:
            pass
    raise ValueError(f"{owner_name} {argument} {raw!r} is not allowed. Pass one of {valid}: {hint}")


@jsii.implements(IAspect)
class HandBuiltPaths:
    """Reports every resource under ``owner`` without the ``<id>`` level, only where CDK wrote a path."""

    def __init__(self, owner: Construct) -> None:
        self._own = f"{owner.node.path}/"
        self._parent = f"{owner.node.scope.node.path}/"

    def visit(self, node: IConstruct) -> None:
        if not CfnResource.is_cfn_resource(node) or not node.node.path.startswith(self._own):
            return
        metadata = node.cfn_options.metadata
        if metadata and PATH_METADATA_KEY in metadata:
            node.add_metadata(PATH_METADATA_KEY, self._parent + node.node.path[len(self._own) :])


@jsii.implements(IValidation)
class PathCollisionValidation:
    """Refuses, at synth, a path a hand built ``owner`` reports that another resource reports or owns too.

    ``owner_type`` is the construct class, named in the message and used to tell which instance owns a rival resource;
    ``remedy`` is the sentence that names the ways out for that construct.
    """

    def __init__(self, owner: Construct, owner_type: type, remedy: str) -> None:
        self._owner = owner
        self._type = owner_type
        self._remedy = remedy

    def _owner_of(self, resource: Construct) -> Optional[Construct]:
        found = resource.node.scope
        while found is not None and not isinstance(found, self._type):
            found = found.node.scope
        return found

    def validate(self) -> list[str]:
        owner = self._owner
        name = self._type.__name__
        mine = {
            r.cfn_options.metadata[PATH_METADATA_KEY]: r
            for r in owner.node.find_all()
            if CfnResource.is_cfn_resource(r) and PATH_METADATA_KEY in (r.cfn_options.metadata or {})
        }
        if not mine:
            return []
        problems = []
        for other in owner.node.scope.node.find_all():
            if other.node.path.startswith(f"{owner.node.path}/") or other is owner:
                continue
            effective = {other.node.path}
            if CfnResource.is_cfn_resource(other):
                effective.add((other.cfn_options.metadata or {}).get(PATH_METADATA_KEY))
            for path in sorted(effective & set(mine)):
                rival = self._owner_of(other)
                if rival is not None and rival.node.path < owner.node.path:
                    continue  # reported once, by the instance that sorts first
                who = f"{name} {rival.node.path}" if rival is not None else f"the construct {other.node.path}"
                problems.append(
                    f"{name} {owner.node.path} with construct_path='hand_built' reports {path}, which {who} "
                    f"also reports or owns. {self._remedy}"
                )
        return problems
