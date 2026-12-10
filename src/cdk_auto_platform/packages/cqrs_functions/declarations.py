from dataclasses import dataclass, field
from typing import Mapping, Optional

from aws_cdk import aws_dynamodb as dynamodb

from cdk_auto_platform.packages.cqrs_functions.feature_site import FeatureKind, FeatureSite, check_name_part


@dataclass(frozen=True)
class TableAccess:
    """One table a function may use. Read only unless write is True; only a command may write.

    write grants the read actions plus put, update and delete on the table and its indexes (the CDK
    grant_read_write_data set). env_name, when given, publishes the table name under that environment variable.
    """

    table: dynamodb.ITable
    write: bool = False
    env_name: Optional[str] = None


@dataclass(frozen=True)
class FunctionDeclaration:
    """What one function needs beyond the shared defaults. Everything is optional."""

    tables: tuple[TableAccess, ...] = ()
    environment: Mapping[str, str] = field(default_factory=dict)
    memory_mb: Optional[int] = None
    timeout_seconds: Optional[int] = None
    reserved_concurrency: Optional[int] = None

    def __post_init__(self):
        value = self.reserved_concurrency
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 1):
            raise ValueError(f"reserved_concurrency must be a positive integer or None but got {value!r}.")


@dataclass(frozen=True)
class FeatureDeclaration:
    """A feature and the functions it declares. A function that is None is not created."""

    domain: str
    feature: str
    command: Optional[FunctionDeclaration] = None
    query: Optional[FunctionDeclaration] = None

    def __post_init__(self):
        check_name_part("domain", self.domain)
        check_name_part("feature", self.feature)
        if self.command is None and self.query is None:
            raise ValueError(
                f"Feature {self.domain}/{self.feature} declares neither a command nor a query, so it would create "
                "nothing. Declare at least one."
            )
        for access in self.query.tables if self.query else ():
            if access.write:
                raise ValueError(
                    f"Feature {self.domain}/{self.feature}: the query declares write access to a table. "
                    "A query reads only; move the write to the command."
                )

    @property
    def name(self) -> str:
        return f"{self.domain}/{self.feature}"

    def sites(self) -> list[tuple[FeatureSite, FunctionDeclaration]]:
        pairs = ((FeatureKind.COMMAND, self.command), (FeatureKind.QUERY, self.query))
        return [(FeatureSite(self.domain, self.feature, kind), decl) for kind, decl in pairs if decl is not None]
