import itertools
import pytest

from cdk_auto_platform.models.auth import (
    AuthMechanism,
    AuthSpec,
    CustomAuthorizerSpec,
    FailMode,
    KeySource,
    RouteGroup,
    Throttle,
    all_valid_combinations,
)

COG = AuthMechanism.COGNITO
CUS = AuthMechanism.CUSTOM_AUTHORIZER
PLAN = AuthMechanism.USAGE_PLAN


def authorizer(**kw):
    args = dict(cache_ttl_seconds=300, fail_mode=FailMode.CLOSED, identity_sources=("method.request.header.Authorization",))
    args.update(kw)
    return CustomAuthorizerSpec(**args)


def group(name="g", routes=("GET /a",), **kw):
    return RouteGroup(name=name, routes=routes, **kw)


# Requirement: every route group has exactly one authenticator


def test_group_with_no_authenticator_names_group_and_lists_valid_ones():
    with pytest.raises(ValueError) as e:
        group(name="orders")
    msg = str(e.value)
    assert "A1" in msg and "orders" in msg
    assert "cognito" in msg and "custom-authorizer" in msg and "public" in msg


def test_group_with_two_authenticators_says_one_per_method():
    with pytest.raises(ValueError, match="one authorizer per method"):
        group(mechanisms=(COG, CUS), user_pool="pool", authorizer=authorizer())


def test_public_with_an_authenticator_is_refused():
    with pytest.raises(ValueError, match="A1"):
        group(public=True, mechanisms=(COG,), user_pool="pool")


def test_public_group_with_throttle_is_valid():
    g = group(public=True, throttle=Throttle(rate_limit=10, burst_limit=20))
    assert g.public and g.throttle.rate_limit == 10


# Requirement: an API without authentication is refused


def test_spec_with_no_groups_raises():
    with pytest.raises(ValueError, match="no declared authentication"):
        AuthSpec(groups=())


def test_uncovered_route_is_named():
    spec = AuthSpec(groups=(group(public=True, routes=("GET /a",)),))
    spec.check_route("GET", "/a")
    with pytest.raises(ValueError, match=r"A2.*DELETE /b"):
        spec.check_route("DELETE", "/b")


def test_path_parameters_and_any_method_match():
    spec = AuthSpec(groups=(group(public=True, routes=("ANY /items/{id}",)),))
    assert spec.group_for("PUT", "/items/7").name == "g"


def test_duplicate_group_names_and_routes_are_refused():
    a = group(name="a", public=True, routes=("GET /x",))
    with pytest.raises(ValueError, match="duplicate group name"):
        AuthSpec(groups=(a, group(name="a", public=True, routes=("GET /y",))))
    with pytest.raises(ValueError, match="can match the same request"):
        AuthSpec(groups=(a, group(name="b", public=True, routes=("GET /x",))))


def test_cognito_requires_a_user_pool():
    with pytest.raises(ValueError, match="A3"):
        group(mechanisms=(COG,))
    with pytest.raises(ValueError, match="A3"):
        group(mechanisms=(COG,), user_pool="")


def test_two_planes_on_different_groups_are_valid():
    people = group(name="people", routes=("GET /me",), mechanisms=(COG,), user_pool="pool")
    machines = group(name="machines", routes=("POST /ingest",), mechanisms=(CUS,), authorizer=authorizer())
    assert len(AuthSpec(groups=(people, machines)).groups) == 2


# Requirement: a meter never stands alone


def test_meter_alone_says_a_key_does_not_authenticate():
    with pytest.raises(ValueError, match="does not authenticate"):
        group(mechanisms=(PLAN,), key_source=KeySource.HEADER)


def test_meter_on_public_requires_abuse_protection_declaration():
    ok = group(public=True, mechanisms=(PLAN,), key_source=KeySource.HEADER, abuse_protection=True)
    assert ok.is_metered
    with pytest.raises(ValueError, match="abuse"):
        group(public=True, mechanisms=(PLAN,), key_source=KeySource.HEADER)


def test_abuse_protection_without_a_public_meter_is_refused():
    with pytest.raises(ValueError, match="abuse_protection"):
        group(mechanisms=(CUS,), authorizer=authorizer(), abuse_protection=True)


def test_meter_on_authenticated_group_is_valid():
    g = group(mechanisms=(CUS, PLAN), authorizer=authorizer(), key_source=KeySource.HEADER)
    assert g.is_metered


def test_meter_needs_a_key_source():
    with pytest.raises(ValueError, match="A5"):
        group(mechanisms=(CUS, PLAN), authorizer=authorizer())


def test_key_source_without_a_meter_is_refused():
    with pytest.raises(ValueError, match="A5"):
        group(public=True, key_source=KeySource.HEADER)


def test_preflight_is_the_only_keyless_method_in_a_metered_group():
    g = group(mechanisms=(CUS, PLAN), authorizer=authorizer(), key_source=KeySource.HEADER)
    assert not g.requires_key("OPTIONS")
    assert g.requires_key("GET") and g.requires_key("POST")
    plain = group(public=True)
    assert not plain.requires_key("GET")


# Requirement: the key source is consistent with the authenticator


def test_authorizer_key_source_on_user_pool_offers_header():
    with pytest.raises(ValueError, match="header"):
        group(mechanisms=(COG, PLAN), user_pool="pool", key_source=KeySource.AUTHORIZER)


def test_authorizer_key_source_on_custom_authorizer_is_valid():
    g = group(mechanisms=(CUS, PLAN), authorizer=authorizer(), key_source=KeySource.AUTHORIZER)
    assert g.key_source is KeySource.AUTHORIZER


# Requirement: the authorizer decisions are explicit


def test_custom_authorizer_without_spec_raises():
    with pytest.raises(ValueError, match="A6"):
        group(mechanisms=(CUS,))


def test_no_fail_mode_raises():
    with pytest.raises(ValueError, match="fail_mode"):
        CustomAuthorizerSpec(cache_ttl_seconds=300, identity_sources=("h",))


def test_no_cache_ttl_raises():
    with pytest.raises(ValueError, match="cache_ttl_seconds"):
        CustomAuthorizerSpec(fail_mode=FailMode.CLOSED, identity_sources=("h",))


def test_open_without_bound_asks_for_the_bound():
    with pytest.raises(ValueError, match="bound"):
        authorizer(fail_mode=FailMode.OPEN, open_reason="upstream is optional")


def test_open_without_reason_asks_for_the_reason():
    with pytest.raises(ValueError, match="reason"):
        authorizer(fail_mode=FailMode.OPEN, open_bound_seconds=60)


def test_open_with_reason_and_bound_is_valid():
    a = authorizer(fail_mode=FailMode.OPEN, open_reason="degraded mode", open_bound_seconds=60)
    assert a.fail_mode is FailMode.OPEN


def test_closed_with_open_details_is_refused():
    with pytest.raises(ValueError, match="closed"):
        authorizer(open_reason="x", open_bound_seconds=1)


def test_ttl_above_maximum_quotes_it():
    with pytest.raises(ValueError, match="3600"):
        authorizer(cache_ttl_seconds=3601)


@pytest.mark.parametrize("ttl", [-1, 1.5, True, "300"])
def test_ttl_must_be_an_integer_in_range(ttl):
    with pytest.raises(ValueError, match="cache_ttl_seconds"):
        authorizer(cache_ttl_seconds=ttl)


def test_ttl_bounds_are_valid():
    assert authorizer(cache_ttl_seconds=3600).cache_ttl_seconds == 3600
    assert authorizer(cache_ttl_seconds=0, identity_sources=()).cache_ttl_seconds == 0


def test_cached_authorizer_needs_identity_sources():
    with pytest.raises(ValueError, match="identity_sources"):
        authorizer(identity_sources=())


# Requirement: a key value is never accepted


def test_key_value_is_not_an_argument():
    with pytest.raises(TypeError):
        group(public=True, api_key_value="secret")
    with pytest.raises(TypeError):
        authorizer(api_key_value="secret")


# Combinations helper


def test_all_valid_combinations_matches_brute_force():
    produced = {(g.authenticator, g.is_metered, g.key_source) for g in all_valid_combinations("pool", authorizer())}
    expected = set()
    for auth, metered, source in itertools.product(["cognito", "custom-authorizer", "public"], [False, True], [None, *KeySource]):
        try:
            kw = {"routes": ("GET /a",)}
            mech = []
            if auth == "public":
                kw["public"] = True
                kw["abuse_protection"] = metered
            else:
                mech.append(COG if auth == "cognito" else CUS)
                kw["user_pool"] = "pool"
                kw["authorizer"] = authorizer()
            if metered:
                mech.append(PLAN)
            g = RouteGroup(name="x", mechanisms=tuple(mech), key_source=source, **kw)
        except ValueError:
            continue
        expected.add((g.authenticator, g.is_metered, g.key_source))
    assert produced == expected
    assert len(produced) == 7


def test_combinations_are_unique_and_named():
    groups = all_valid_combinations("pool", authorizer())
    names = [g.name for g in groups]
    assert len(set(names)) == len(names) == 7
    AuthSpec(groups=tuple(RouteGroup(**{**g.__dict__, "routes": (f"GET /{i}",)}) for i, g in enumerate(groups)))


@pytest.mark.parametrize(
    "a,b",
    [
        ("ANY /*", "GET /me"),
        ("GET /x", "ANY /x"),
        ("GET /items/{id}", "GET /items/7"),
        ("GET /items/*", "GET /items"),
        ("GET /a/*", "GET /a/b/{c}"),
        ("GET /{a}/x", "GET /y/{b}"),
    ],
)
def test_overlapping_routes_across_groups_are_refused(a, b):
    with pytest.raises(ValueError, match="can match the same request"):
        AuthSpec(groups=(group(name="a", public=True, routes=(a,)), group(name="b", public=True, routes=(b,))))
    with pytest.raises(ValueError, match="can match the same request"):
        AuthSpec(groups=(group(name="b", public=True, routes=(b,)), group(name="a", public=True, routes=(a,))))


@pytest.mark.parametrize("a,b", [("GET /x", "POST /x"), ("GET /a/*", "GET /b/*"), ("GET /items/{id}", "GET /items/7/x"), ("GET /x", "GET /xy")])
def test_disjoint_routes_across_groups_are_accepted(a, b):
    AuthSpec(groups=(group(name="a", public=True, routes=(a,)), group(name="b", public=True, routes=(b,))))


@pytest.mark.parametrize("bad", [0, False, [], object()])
def test_a_falsy_or_foreign_user_pool_is_refused(bad):
    with pytest.raises(ValueError, match="A3"):
        group(mechanisms=(COG,), user_pool=bad)


def test_an_object_with_a_user_pool_id_is_accepted():
    class Pool:
        user_pool_id = "p-1"

    group(mechanisms=(COG,), user_pool=Pool())
