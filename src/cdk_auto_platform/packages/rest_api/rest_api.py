from typing import Any, Mapping, Optional, Sequence, Set, Tuple

from aws_cdk import Aspects, Names
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as lambda_
from constructs import Construct

from cdk_auto_platform.models.auth import RouteGroup, Throttle
from cdk_auto_platform.packages.rest_api import checks, settings
from cdk_auto_platform.packages.rest_api.alarms import ApiAlarms, add_alarms
from cdk_auto_platform.packages.rest_api.gateway_responses import add_cors_gateway_responses
from cdk_auto_platform.packages.rest_api.guard import SynthValidation, UnprotectedMethodGuard

COMMANDS, QUERIES = "commands", "queries"
# A command changes state (POST) and a query reads it (GET); the proxy resource below each carries one method.
_METHOD = {COMMANDS: "POST", QUERIES: "GET"}
_OPTION_FIELDS = (
    "api_key_required",
    "authorization_scopes",
    "authorization_type",
    "authorizer",
    "method_responses",
    "operation_name",
    "request_models",
    "request_parameters",
    "request_validator",
    "request_validator_options",
)


def _route(method: str, path: str) -> str:
    return f"{method} {path}"


def _method_kwargs(options: apigw.MethodOptions) -> dict:
    values = {name: getattr(options, name, None) for name in _OPTION_FIELDS}
    return {name: value for name, value in values.items() if value is not None}


class RestApiPackage(Construct):
    """A REST API with a stage, required throttles, CORS on gateway errors and per feature proxy routes.

    Authorization is a required strategy: building without one raises, and a method that is neither protected nor
    in the public lists fails synth. A feature that is not in the public lists is protected. The ids of the API, the
    stage and the authorizer are parameters so an adopter keeps the logical ids it already deployed.

    Each enrolled feature gets ``/<feature>/commands/{proxy+}`` (POST) and ``/<feature>/queries/{proxy+}`` (GET)
    with a proxy integration to the function given for that side.
    """

    def __init__(
        self,
        scope: Construct,
        id: str,
        *,
        stage_name: Optional[str] = None,
        stage_throttle: Optional[Throttle] = None,
        authorization: Any = None,
        allow_origin: Optional[str] = None,
        public_commands: Sequence[str] = (),
        public_queries: Sequence[str] = (),
        public_routes: Sequence[str] = (),
        route_throttles: Optional[Mapping[str, Throttle]] = None,
        alarms: Optional[ApiAlarms] = None,
        api_logical_id: Optional[str] = None,
        stage_logical_id: Optional[str] = None,
        authorizer_logical_id: Optional[str] = None,
        rest_api_name: Optional[str] = None,
        invoke_permissions: str = "per_route",
    ):
        cfg = settings.validate(**{k: v for k, v in locals().items() if k not in ("self", "scope", "id", "__class__")})
        super().__init__(scope, id)
        self._cfg = cfg
        self._enrolled: Set[str] = set()
        self._routes: Set[str] = set()
        self._granted: Set[str] = set()
        self._features: dict = {COMMANDS: set(), QUERIES: set()}
        self._public_routes: Set[str] = set(cfg.public_routes)
        for route in cfg.public_routes:
            self._decide(*route.split(" ", 1), declared_public=True)
        self.api = self._create_api()
        self._apply_logical_ids()
        add_cors_gateway_responses(self.api, cfg.allow_origin)
        Aspects.of(self).add(UnprotectedMethodGuard(self._public_routes))
        self.node.add_validation(SynthValidation(self._declarations_not_enrolled))
        if cfg.alarms is not None:
            add_alarms(self, self.api.deployment_stage, cfg.alarms)

    @property
    def authorization(self) -> Any:
        """The authorization strategy this API was built with."""
        return self._cfg.authorization

    def enrol_feature(self, feature: str, *, commands: Optional[lambda_.IFunction] = None, queries: Optional[lambda_.IFunction] = None) -> None:
        """Add the command and/or query proxy routes of a feature; nothing is added when any route is refused."""
        checks.check_feature(feature)
        functions = {COMMANDS: commands, QUERIES: queries}
        if not any(functions.values()):
            raise ValueError(f"Feature {feature!r} needs at least one of commands or queries.")
        if feature in self._enrolled:
            raise ValueError(f"Feature {feature!r} is already enrolled; enrol each feature once with both its functions.")
        plan = [(kind, fn, self._decide_feature(feature, kind)) for kind, fn in functions.items() if fn]
        resource = self.api.root.add_resource(feature)
        for kind, fn, options in plan:
            self._add_proxy(resource, feature, kind, fn, options)
        self._enrolled.add(feature)

    def _decide_feature(self, feature: str, kind: str) -> apigw.MethodOptions:
        public = feature in getattr(self._cfg, f"public_{kind}")
        route = self._feature_route(feature, kind)
        options = self._decide(*route.split(" ", 1), declared_public=public)
        if public:
            self._public_routes.add(route)
        return options

    def _decide(self, method: str, path: str, *, declared_public: bool) -> apigw.MethodOptions:
        """The options one method carries: open only when declared public, else the strategy's for its route group."""
        spec = self._cfg.authorization.auth_spec
        group = self._covering_group(method, path) if declared_public else spec.group_for(method, path)
        if declared_public:
            self._refuse_protected(group, method, path)
            return self._with_key(apigw.MethodOptions(authorization_type=apigw.AuthorizationType.NONE), group, method)
        self._refuse_open(group, method, path)
        return self._with_key(self._cfg.authorization.method_options(group), group, method)

    @staticmethod
    def _with_key(options: apigw.MethodOptions, group: Optional[RouteGroup], method: str) -> apigw.MethodOptions:
        """A9: a method of a metered group requires the key, whichever strategy built its options."""
        if group is None or not group.requires_key(method):
            return options
        return apigw.MethodOptions(**{**_method_kwargs(options), "api_key_required": True})

    def _covering_group(self, method: str, path: str) -> Optional[RouteGroup]:
        try:
            return self._cfg.authorization.auth_spec.group_for(method, path)
        except ValueError:
            return None

    @staticmethod
    def _refuse_protected(group: Optional[RouteGroup], method: str, path: str) -> None:
        if group is not None and not group.public:
            raise ValueError(
                f"{_route(method, path)} is in the public lists but the AuthSpec protects it (route group {group.name!r}); "
                "make the two agree so the public list is the only way a route is open."
            )

    @staticmethod
    def _refuse_open(group: RouteGroup, method: str, path: str) -> None:
        if group.public:
            raise ValueError(
                f"{_route(method, path)} is public in the AuthSpec (route group {group.name!r}) but absent from the public lists; "
                "add its feature to public_commands or public_queries (or public_routes), or protect the route group."
            )

    @staticmethod
    def _feature_route(feature: str, kind: str) -> str:
        return _route(_METHOD[kind], f"/{feature}/{kind}/{{proxy+}}")

    def _add_proxy(self, resource: apigw.Resource, feature: str, kind: str, fn: lambda_.IFunction, options: apigw.MethodOptions) -> None:
        proxy = resource.add_resource(kind).add_resource("{proxy+}")
        method = proxy.add_method(_METHOD[kind], apigw.LambdaIntegration(fn, proxy=True), **_method_kwargs(options))
        if self._cfg.invoke_permissions == "per_function":
            self._collapse_permissions(method, fn)
        self._features[kind].add(feature)
        self._routes.add(self._feature_route(feature, kind))

    def _collapse_permissions(self, method: apigw.Method, fn: lambda_.IFunction) -> None:
        """Replace the per route statements the integration made with one statement per function, scoped to this API.

        A function that took no statement (an imported one) gets none, so both modes grant the same functions.
        """
        created = [child for child in method.node.children if isinstance(child, lambda_.CfnPermission)]
        for permission in created:
            method.node.try_remove_child(permission.node.id)
        key = Names.node_unique_id(fn.node)
        if not created or key in self._granted:
            return
        self._granted.add(key)
        lambda_.CfnPermission(
            self,
            f"InvokeFrom{key}",
            action="lambda:InvokeFunction",
            function_name=fn.function_arn,
            principal="apigateway.amazonaws.com",
            source_arn=self.api.arn_for_execute_api("*", "/*", "*"),
        )

    def _create_api(self) -> apigw.RestApi:
        cfg = self._cfg
        method_options = {
            f"{path}/{method}": apigw.MethodDeploymentOptions(throttling_rate_limit=t.rate_limit, throttling_burst_limit=t.burst_limit)
            for method, path, t in ((*route.split(" ", 1), t) for route, t in cfg.route_throttles.items())
        }
        return apigw.RestApi(
            self,
            "Api",
            rest_api_name=cfg.rest_api_name,
            cloud_watch_role=False,  # the account wide API Gateway log role is the account owner's, never a side effect
            deploy_options=apigw.StageOptions(
                stage_name=cfg.stage_name,
                throttling_rate_limit=cfg.stage_throttle.rate_limit,
                throttling_burst_limit=cfg.stage_throttle.burst_limit,
                method_options=method_options,
            ),
        )

    def _apply_logical_ids(self) -> None:
        cfg = self._cfg
        targets = (
            (cfg.api_logical_id, self.api),
            (cfg.stage_logical_id, self.api.deployment_stage),
            (cfg.authorizer_logical_id, cfg.authorization.authorizer),
        )
        for logical_id, construct in targets:
            if logical_id is not None:
                construct.node.default_child.override_logical_id(logical_id)

    def _declarations_not_enrolled(self) -> list:
        routes = self._routes
        problems = [f"route_throttles entry {r!r} names a route that was never enrolled." for r in self._cfg.route_throttles if r not in routes]
        for kind in (COMMANDS, QUERIES):
            listed = getattr(self._cfg, f"public_{kind}")
            problems += [f"public_{kind} entry {f!r} names a feature that was never enrolled." for f in listed if f not in self._features[kind]]
        return problems
