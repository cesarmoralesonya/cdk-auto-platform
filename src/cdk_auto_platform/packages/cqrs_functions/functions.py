from dataclasses import dataclass
from typing import Callable, Mapping, Optional, Sequence

from aws_cdk import aws_lambda as lambda_
from constructs import Construct

from cdk_auto_platform.models.tenants.tenant_base import TenantBase
from cdk_auto_platform.modules.custom_lambda.infrastructure import (
    LambdaConfig,
    LambdaParams,
    LambdaPlatform,
    LambdaPug,
)
from cdk_auto_platform.packages.cqrs_functions.declarations import (
    FeatureDeclaration,
    FunctionDeclaration,
    TableAccess,
)
from cdk_auto_platform.packages.cqrs_functions.feature_site import FeatureKind, FeatureSite
from cdk_auto_platform.packages.deterministic_references.names import deterministic_name

Hook = Callable[[FeatureSite, lambda_.IFunction], None]


def _function_name(tenant: TenantBase, lambda_name: str) -> str:
    """The full function name the pug will build, checked against the Lambda limits at synth."""
    return deterministic_name((tenant.company, tenant.product.value), tenant.environment.value, lambda_name)


def _plan(features: Sequence[FeatureDeclaration]) -> list[tuple[FeatureSite, FunctionDeclaration]]:
    if isinstance(features, (str, bytes)):
        raise ValueError(f"features must be a list of FeatureDeclaration, not the string {features!r}.")
    features = tuple(features)
    if not features:
        raise ValueError("CqrsFunctions needs at least one feature.")
    wrong = [f for f in features if not isinstance(f, FeatureDeclaration)]
    if wrong:
        raise ValueError(f"features must hold FeatureDeclaration objects but got {wrong[0]!r}.")
    seen: dict[str, FeatureDeclaration] = {}
    for declaration in features:
        if declaration.name in seen:
            raise ValueError(
                f"Feature {declaration.name} is declared twice. Each domain and feature name must be declared once; "
                "put the command and the query in one declaration."
            )
        seen[declaration.name] = declaration
    return [pair for declaration in features for pair in declaration.sites()]


def _check_unique(values: Mapping[str, str], what: str, hint: str) -> None:
    owners: dict[str, str] = {}
    for site_key, value in values.items():
        if value in owners:
            raise ValueError(f"{owners[value]} and {site_key} get the same {what} '{value}'. {hint}")
        owners[value] = site_key


def _check_logical_ids(logical_ids: Mapping[str, str], plan) -> None:
    known = {site.key for site, _ in plan}
    unknown = sorted(set(logical_ids) - known)
    if unknown:
        raise ValueError(f"logical_ids names sites that are not built: {unknown}. Valid keys: {sorted(known)}.")
    _check_unique(logical_ids, "logical id", "Each function needs its own.")


def _merged_environment(
    site: FeatureSite, declaration: FunctionDeclaration, base: Mapping[str, str], extra: Mapping[str, str]
) -> dict[str, str]:
    environment = {**base, **extra, **declaration.environment}
    bad = sorted(k for k, v in environment.items() if not (isinstance(k, str) and isinstance(v, str)))
    if bad:
        raise ValueError(
            f"{site.domain}/{site.feature} ({site.kind.value}): environment names and values must be strings, "
            f"check {bad}."
        )
    for access in declaration.tables:
        if access.env_name is None:
            continue
        if access.env_name in environment:
            raise ValueError(
                f"{site.domain}/{site.feature} ({site.kind.value}): the table environment variable "
                f"'{access.env_name}' is already set. Rename one of them."
            )
        environment[access.env_name] = access.table.table_name
    return environment


def _config(base: LambdaConfig, declaration: FunctionDeclaration) -> LambdaConfig:
    values = base.model_dump()
    if declaration.memory_mb is not None:
        values["memory_size_mb"] = declaration.memory_mb
    if declaration.timeout_seconds is not None:
        values["timeout_seconds"] = declaration.timeout_seconds
    return LambdaConfig(**values)


def _grant_tables(function: lambda_.IFunction, tables: Sequence[TableAccess]) -> None:
    for access in tables:
        if access.write:
            access.table.grant_read_write_data(function)
        else:
            access.table.grant_read_data(function)


def _default_name(site: FeatureSite) -> str:
    return site.default_name


def _check_hook(hook) -> None:
    if hook is not None and not callable(hook):
        raise ValueError(f"hook must be a callable (site, function) or None but got {hook!r}.")


def _names(plan, tenant: TenantBase, name_for: Callable[[FeatureSite], str]) -> dict[str, str]:
    names = {site.key: name_for(site) for site, _ in plan}
    _check_unique(names, "function name", "Give each function its own name.")
    for lambda_name in names.values():
        _function_name(tenant, lambda_name)
    return names


@dataclass(frozen=True)
class _Settings:
    """The arguments shared by every function, so one function is built from a site and its declaration."""

    platform: LambdaPlatform
    configs: Mapping[FeatureKind, LambdaConfig]
    source_for: Callable[[FeatureSite], str]
    base_environment: Mapping[str, str]
    environment_for: Optional[Callable[[FeatureSite], Mapping[str, str]]]
    exclude_for: Optional[Callable[[FeatureSite], Sequence[str]]]
    architecture: lambda_.Architecture
    tracing: lambda_.Tracing

    def params(self, site: FeatureSite, declaration: FunctionDeclaration, lambda_name: str) -> LambdaParams:
        extra = self.environment_for(site) if self.environment_for else {}
        exclude = self.exclude_for(site) if self.exclude_for else None
        return LambdaParams(
            lambda_name=lambda_name,
            lambda_platform=self.platform,
            relative_path=self.source_for(site),
            lambda_config=_config(self.configs[site.kind], declaration),
            lambda_environment=_merged_environment(site, declaration, self.base_environment, extra),
            exclude=exclude,
            architecture=self.architecture,
            tracing=self.tracing,
        )


def _finish(site, declaration, function, logical_id, hook) -> None:
    cfn = function.node.default_child
    if logical_id:
        cfn.override_logical_id(logical_id)
    if declaration.reserved_concurrency is not None:
        cfn.reserved_concurrent_executions = declaration.reserved_concurrency
    _grant_tables(function, declaration.tables)
    if hook is not None:
        hook(site, function)


class CqrsFunctions:
    """One command function and one query function per declared feature, built with LambdaPug.

    The functions are created directly under scope, like MultiTable, so adopting the package does not move a
    construct path. Beyond what LambdaPug builds (logs, and trace writes while tracing is on) the role holds only
    the declared table access; everything else is attached by the hook, which is called once per function with its
    site and the function. Secrets are read at runtime by name: never put a secret value in an environment.

    commands and queries map "<domain>_<feature>" to the function; functions lists all of them in build order.
    Everything is validated before the first function is created, so a refused request adds nothing to scope.
    """

    def __init__(
        self,
        scope: Construct,
        tenant: TenantBase,
        features: Sequence[FeatureDeclaration],
        *,
        source_for: Callable[[FeatureSite], str],
        platform: LambdaPlatform,
        command_config: LambdaConfig,
        query_config: LambdaConfig,
        base_environment: Optional[Mapping[str, str]] = None,
        environment_for: Optional[Callable[[FeatureSite], Mapping[str, str]]] = None,
        exclude_for: Optional[Callable[[FeatureSite], Sequence[str]]] = None,
        name_for: Optional[Callable[[FeatureSite], str]] = None,
        logical_ids: Optional[Mapping[str, str]] = None,
        hook: Optional[Hook] = None,
        architecture: lambda_.Architecture = lambda_.Architecture.ARM_64,
        tracing: lambda_.Tracing = lambda_.Tracing.ACTIVE,
    ) -> None:
        _check_hook(hook)
        plan = _plan(features)
        names = _names(plan, tenant, name_for or _default_name)
        ids = dict(logical_ids or {})
        _check_logical_ids(ids, plan)
        settings = _Settings(
            platform=platform,
            configs={FeatureKind.COMMAND: command_config, FeatureKind.QUERY: query_config},
            source_for=source_for,
            base_environment=dict(base_environment or {}),
            environment_for=environment_for,
            exclude_for=exclude_for,
            architecture=architecture,
            tracing=tracing,
        )
        self.commands: dict[str, lambda_.IFunction] = {}
        self.queries: dict[str, lambda_.IFunction] = {}
        self.functions: list[lambda_.IFunction] = []
        for site, declaration in plan:
            function = LambdaPug(scope, tenant, settings.params(site, declaration, names[site.key])).play()
            _finish(site, declaration, function, ids.get(site.key), hook)
            self._register(site, function)

    def _register(self, site: FeatureSite, function: lambda_.IFunction) -> None:
        registry = self.commands if site.kind is FeatureKind.COMMAND else self.queries
        registry[f"{site.domain}_{site.feature}"] = function
        self.functions.append(function)
