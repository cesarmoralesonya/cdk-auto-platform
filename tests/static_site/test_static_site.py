"""Synthesised output of StaticSite (spec: static-site-hosting)."""

import json

import pytest
from aws_cdk import App, RemovalPolicy, Stack
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_route53 as route53
from aws_cdk.assertions import Match, Template

from cdk_auto_platform.packages.static_site import StaticSite

ENV = {"account": "111111111111", "region": "eu-west-1"}
CERT_ARN = "arn:aws:acm:us-east-1:111111111111:certificate/11111111-2222-3333-4444-555555555555"


@pytest.fixture
def stack() -> Stack:
    return Stack(App(), "S", env=ENV)


@pytest.fixture
def certificate(stack):
    return acm.Certificate.from_certificate_arn(stack, "Cert", CERT_ARN)


@pytest.fixture
def zone(stack):
    return route53.HostedZone.from_hosted_zone_attributes(
        stack, "Zone", hosted_zone_id="Z0000000000000", zone_name="example.com"
    )


def build(stack, certificate, zone, **overrides):
    args = {"certificate": certificate, "hosted_zone": zone, "domain_names": ["www.example.com"]}
    args.update(overrides)
    return StaticSite(stack, "Site", **args)


def template(stack) -> Template:
    return Template.from_stack(stack)


# Requirement: The bucket is private
def test_public_access_is_fully_blocked(stack, certificate, zone):
    build(stack, certificate, zone)
    template(stack).has_resource_properties(
        "AWS::S3::Bucket",
        {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            }
        },
    )


def test_bucket_is_encrypted_and_owner_enforced(stack, certificate, zone):
    build(stack, certificate, zone)
    t = template(stack)
    t.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "BucketEncryption": {
                "ServerSideEncryptionConfiguration": [
                    {"ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}
                ]
            },
            "OwnershipControls": {"Rules": [{"ObjectOwnership": "BucketOwnerEnforced"}]},
        },
    )


def test_tls_is_enforced_by_a_deny_statement(stack, certificate, zone):
    build(stack, certificate, zone)
    statements = _bucket_policy_statements(template(stack))
    denies = [s for s in statements if s["Effect"] == "Deny"]
    assert any(s["Condition"] == {"Bool": {"aws:SecureTransport": "false"}} for s in denies)


def test_exactly_one_bucket_and_it_is_not_a_website(stack, certificate, zone):
    build(stack, certificate, zone)
    t = template(stack)
    t.resource_count_is("AWS::S3::Bucket", 1)
    props = next(iter(t.find_resources("AWS::S3::Bucket").values()))["Properties"]
    assert "WebsiteConfiguration" not in props


def test_no_allow_statement_names_a_wildcard_principal(stack, certificate, zone):
    build(stack, certificate, zone)
    for st in _bucket_policy_statements(template(stack)):
        if st["Effect"] == "Allow":
            assert st["Principal"] != "*"
            assert st["Principal"] != {"AWS": "*"}


def test_only_the_distribution_may_read_the_bucket(stack, certificate, zone):
    build(stack, certificate, zone)
    allows = [s for s in _bucket_policy_statements(template(stack)) if s["Effect"] == "Allow"]
    assert len(allows) == 1
    allow = allows[0]
    assert allow["Principal"] == {"Service": "cloudfront.amazonaws.com"}
    assert allow["Action"] == "s3:GetObject"
    assert "AWS:SourceArn" in json.dumps(allow["Condition"])


def test_bucket_is_retained_by_default(stack, certificate, zone):
    build(stack, certificate, zone)
    template(stack).has_resource("AWS::S3::Bucket", {"DeletionPolicy": "Retain", "UpdateReplacePolicy": "Retain"})


def test_bucket_destroy_is_an_explicit_opt_in_without_object_deletion(stack, certificate, zone):
    build(stack, certificate, zone, removal_policy=RemovalPolicy.DESTROY)
    t = template(stack)
    t.has_resource("AWS::S3::Bucket", {"DeletionPolicy": "Delete"})
    t.resource_count_is("Custom::S3AutoDeleteObjects", 0)


def test_bucket_name_is_a_parameter_and_has_no_default(stack, certificate, zone):
    build(stack, certificate, zone)
    props = next(iter(template(stack).find_resources("AWS::S3::Bucket").values()))["Properties"]
    assert "BucketName" not in props


def test_bucket_name_is_used_when_given(stack, certificate, zone):
    build(stack, certificate, zone, bucket_name="acme-web-prod")
    template(stack).has_resource_properties("AWS::S3::Bucket", {"BucketName": "acme-web-prod"})


# Requirement: HTTP redirects to HTTPS
def test_default_behaviour_redirects_to_https(stack, certificate, zone):
    build(stack, certificate, zone)
    template(stack).has_resource_properties(
        "AWS::CloudFront::Distribution",
        {"DistributionConfig": {"DefaultCacheBehavior": {"ViewerProtocolPolicy": "redirect-to-https"}}},
    )


def test_viewers_need_tls_1_2_and_the_alias_uses_the_certificate(stack, certificate, zone):
    build(stack, certificate, zone)
    template(stack).has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": {
                "Aliases": ["www.example.com"],
                "ViewerCertificate": {
                    "AcmCertificateArn": CERT_ARN,
                    "MinimumProtocolVersion": "TLSv1.2_2021",
                    "SslSupportMethod": "sni-only",
                },
            }
        },
    )


def test_distribution_reaches_the_bucket_through_origin_access_control(stack, certificate, zone):
    build(stack, certificate, zone)
    t = template(stack)
    t.resource_count_is("AWS::CloudFront::OriginAccessControl", 1)
    t.has_resource_properties(
        "AWS::CloudFront::OriginAccessControl",
        {"OriginAccessControlConfig": Match.object_like({"SigningBehavior": "always", "OriginAccessControlOriginType": "s3"})},
    )
    t.resource_count_is("AWS::CloudFront::CloudFrontOriginAccessIdentity", 0)


def test_index_is_the_default_root_object_and_overridable(stack, certificate, zone):
    build(stack, certificate, zone)
    template(stack).has_resource_properties(
        "AWS::CloudFront::Distribution", {"DistributionConfig": {"DefaultRootObject": "index.html"}}
    )
    other = Stack(App(), "Other", env=ENV)
    build(other, acm.Certificate.from_certificate_arn(other, "C", CERT_ARN), _zone(other), default_root_object="home.html")
    template(other).has_resource_properties(
        "AWS::CloudFront::Distribution", {"DistributionConfig": {"DefaultRootObject": "home.html"}}
    )


def test_cache_and_headers_policies_are_parameters(stack, certificate, zone):
    policy = cloudfront.CachePolicy.CACHING_DISABLED
    headers = cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS
    build(stack, certificate, zone, cache_policy=policy, response_headers_policy=headers)
    template(stack).has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": {
                "DefaultCacheBehavior": {
                    "CachePolicyId": policy.cache_policy_id,
                    "ResponseHeadersPolicyId": headers.response_headers_policy_id,
                }
            }
        },
    )


# Requirement: A certificate is required
def test_missing_certificate_raises_and_names_the_argument(stack, zone):
    with pytest.raises(ValueError, match="certificate"):
        StaticSite(stack, "Site", hosted_zone=zone, domain_names=["www.example.com"])


def test_none_certificate_raises_and_names_the_argument(stack, zone):
    with pytest.raises(ValueError, match="certificate"):
        StaticSite(stack, "Site", certificate=None, hosted_zone=zone, domain_names=["www.example.com"])


def test_nothing_is_created_when_the_certificate_is_missing(stack, zone):
    with pytest.raises(ValueError):
        StaticSite(stack, "Site", hosted_zone=zone, domain_names=["www.example.com"])
    assert stack.node.try_find_child("Site") is None or not stack.node.find_child("Site").node.children


# Requirement: SPA responses are opt in
def test_no_custom_error_response_when_not_requested(stack, certificate, zone):
    build(stack, certificate, zone)
    config = _distribution_config(template(stack))
    assert "CustomErrorResponses" not in config


def test_spa_option_maps_403_and_404_to_the_index_with_200(stack, certificate, zone):
    build(stack, certificate, zone, spa=True)
    responses = _distribution_config(template(stack))["CustomErrorResponses"]
    by_code = {r["ErrorCode"]: r for r in responses}
    assert set(by_code) == {403, 404}
    for response in by_code.values():
        assert response["ResponseCode"] == 200
        assert response["ResponsePagePath"] == "/index.html"


def test_spa_page_follows_the_default_root_object(stack, certificate, zone):
    build(stack, certificate, zone, spa=True, default_root_object="app.html")
    responses = _distribution_config(template(stack))["CustomErrorResponses"]
    assert {r["ResponsePagePath"] for r in responses} == {"/app.html"}


def test_spa_error_caching_is_short(stack, certificate, zone):
    build(stack, certificate, zone, spa=True)
    for response in _distribution_config(template(stack))["CustomErrorResponses"]:
        assert response["ErrorCachingMinTTL"] <= 60


@pytest.mark.parametrize("value", ["yes", 1, None])
def test_spa_must_be_a_real_boolean(stack, certificate, zone, value):
    with pytest.raises(ValueError, match="spa"):
        build(stack, certificate, zone, spa=value)


# DNS records
def test_alias_records_point_at_the_distribution(stack, certificate, zone):
    build(stack, certificate, zone)
    t = template(stack)
    t.resource_count_is("AWS::Route53::RecordSet", 2)
    for record_type in ("A", "AAAA"):
        t.has_resource_properties(
            "AWS::Route53::RecordSet",
            {
                "Name": "www.example.com.",
                "Type": record_type,
                "HostedZoneId": "Z0000000000000",
                "AliasTarget": Match.object_like({"DNSName": Match.any_value()}),
            },
        )


def test_each_domain_name_gets_its_own_alias_pair(stack, certificate, zone):
    build(stack, certificate, zone, domain_names=["example.com", "www.example.com"])
    t = template(stack)
    t.resource_count_is("AWS::Route53::RecordSet", 4)
    config = _distribution_config(t)
    assert sorted(config["Aliases"]) == ["example.com", "www.example.com"]


def test_records_and_aliases_match_exactly(stack, certificate, zone):
    build(stack, certificate, zone, domain_names=["a.example.com", "b.example.com"])
    t = template(stack)
    names = {r["Properties"]["Name"] for r in t.find_resources("AWS::Route53::RecordSet").values()}
    assert names == {"a.example.com.", "b.example.com."}


# Input validation (fail closed)
@pytest.mark.parametrize(
    "names",
    [
        [],
        "www.example.com",
        ["*.example.com"],
        ["www.example.com", "WWW.example.com"],
        ["www.example.com."],
        [" www.example.com"],
        ["www.example.com/path"],
        ["www example.com"],
        [""],
        [None],
        ["-bad.example.com"],
        ["a" * 64 + ".example.com"],
    ],
)
def test_bad_domain_names_raise_and_name_the_argument(stack, certificate, zone, names):
    with pytest.raises(ValueError, match="domain_names"):
        build(stack, certificate, zone, domain_names=names)


def test_domain_name_is_required(stack, certificate, zone):
    with pytest.raises(ValueError, match="domain_names"):
        StaticSite(stack, "Site", certificate=certificate, hosted_zone=zone)


def test_hosted_zone_is_required(stack, certificate):
    with pytest.raises(ValueError, match="hosted_zone"):
        StaticSite(stack, "Site", certificate=certificate, domain_names=["www.example.com"])


def test_domain_outside_the_zone_raises(stack, certificate, zone):
    with pytest.raises(ValueError, match="domain_names"):
        build(stack, certificate, zone, domain_names=["www.example.org"])


def test_a_lookalike_suffix_is_outside_the_zone(stack, certificate, zone):
    with pytest.raises(ValueError, match="domain_names"):
        build(stack, certificate, zone, domain_names=["www.badexample.com"])


def test_zone_apex_is_allowed(stack, certificate, zone):
    build(stack, certificate, zone, domain_names=["example.com"])
    assert _distribution_config(template(stack))["Aliases"] == ["example.com"]


def test_domain_names_are_normalised_to_lower_case(stack, certificate, zone):
    build(stack, certificate, zone, domain_names=["WWW.Example.com"])
    assert _distribution_config(template(stack))["Aliases"] == ["www.example.com"]


# Logical ids stay stable when the list is reordered
def test_logical_ids_do_not_depend_on_the_order_of_names(certificate, zone):
    first = _synth_ids(["a.example.com", "b.example.com"])
    second = _synth_ids(["b.example.com", "a.example.com"])
    assert first == second


def test_names_that_differ_only_by_a_hyphen_do_not_collide(stack, certificate, zone):
    build(stack, certificate, zone, domain_names=["a-b.example.com", "ab.example.com"])
    template(stack).resource_count_is("AWS::Route53::RecordSet", 4)


# The construct exposes what a consumer needs and nothing else is hidden
def test_public_attributes(stack, certificate, zone):
    site = build(stack, certificate, zone)
    assert site.bucket is not None
    assert site.distribution is not None
    assert site.domain_names == ("www.example.com",)


# No product default anywhere
def test_no_product_names_in_the_template(stack, certificate, zone):
    build(stack, certificate, zone)
    text = json.dumps(template(stack).to_json()).lower()
    for word in ("xtellaris", "iden-q", "idenq"):
        assert word not in text


def test_nothing_is_added_beyond_the_expected_resource_types(stack, certificate, zone):
    build(stack, certificate, zone)
    types = {r["Type"] for r in template(stack).to_json()["Resources"].values()}
    assert types == {
        "AWS::S3::Bucket",
        "AWS::S3::BucketPolicy",
        "AWS::CloudFront::Distribution",
        "AWS::CloudFront::OriginAccessControl",
        "AWS::Route53::RecordSet",
    }


def _zone(stack):
    return route53.HostedZone.from_hosted_zone_attributes(
        stack, "Zone", hosted_zone_id="Z0000000000000", zone_name="example.com"
    )


def _synth_ids(names):
    stack = Stack(App(), "S", env=ENV)
    cert = acm.Certificate.from_certificate_arn(stack, "Cert", CERT_ARN)
    StaticSite(stack, "Site", certificate=cert, hosted_zone=_zone(stack), domain_names=names)
    return sorted(Template.from_stack(stack).to_json()["Resources"])


def _bucket_policy_statements(t: Template):
    policies = t.find_resources("AWS::S3::BucketPolicy")
    assert len(policies) == 1
    return next(iter(policies.values()))["Properties"]["PolicyDocument"]["Statement"]


def _distribution_config(t: Template) -> dict:
    return next(iter(t.find_resources("AWS::CloudFront::Distribution").values()))["Properties"]["DistributionConfig"]
