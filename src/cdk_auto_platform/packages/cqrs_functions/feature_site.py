from dataclasses import dataclass
from enum import Enum


class FeatureKind(Enum):
    """The two functions a feature can have."""

    COMMAND = "command"
    QUERY = "query"

    @property
    def suffix(self) -> str:
        """The plural used in default function names: commands, queries."""
        return "commands" if self is FeatureKind.COMMAND else "queries"


def check_name_part(label: str, value) -> None:
    """A domain or feature name: non empty and free of '/', which separates the parts of a site key."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"The {label} must be a non empty string but got {value!r}.")
    if "/" in value:
        raise ValueError(f"The {label} '{value}' contains '/', which separates domain, feature and kind in a site key.")


@dataclass(frozen=True)
class FeatureSite:
    """One function of one feature: the unit the hook, the ids and the callbacks are keyed on."""

    domain: str
    feature: str
    kind: FeatureKind

    def __post_init__(self):
        for label, value in (("domain", self.domain), ("feature", self.feature)):
            check_name_part(label, value)
        if not isinstance(self.kind, FeatureKind):
            raise ValueError(f"FeatureSite.kind must be a FeatureKind but got {self.kind!r}.")

    @property
    def key(self) -> str:
        """The key of this site in the logical_ids mapping: domain/feature/kind."""
        return f"{self.domain}/{self.feature}/{self.kind.value}"

    @property
    def default_name(self) -> str:
        return f"{self.domain}-{self.feature}-{self.kind.suffix}"
