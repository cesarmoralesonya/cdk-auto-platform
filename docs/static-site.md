# Static site hosting

`cdk_auto_platform.packages.static_site.StaticSite` serves a web client from a private S3 bucket through a CloudFront
distribution, with one alias record pair (A and AAAA) per domain name. It is infrastructure only: it does not publish
the built assets, add a firewall, or hold the domain or cache rules of any product. Names, ids and accounts are always
parameters; the construct has no product default.

```python
from cdk_auto_platform.packages.static_site import StaticSite

site = StaticSite(
    self, "WebClient",
    certificate=certificate,            # required, ACM, issued in us-east-1
    hosted_zone=zone,                   # required, the zone that holds the names
    domain_names=["www.example.com"],   # required, plain host names inside the zone
    spa=True,                           # optional, see below
)
site.bucket        # publish the built assets here with your own deployment role
site.distribution  # invalidate it after a publish
```

## Rules

| Rule | Behaviour |
|---|---|
| Bucket | All four public access blocks on, S3 managed encryption, `BucketOwnerEnforced` (no ACLs), no website hosting, TLS enforced. |
| Reader | Only this distribution, through an origin access control. The bucket policy allows `s3:GetObject` to `cloudfront.amazonaws.com` conditioned on the distribution ARN. Nothing else is allowed. |
| Writer | Nobody. The construct grants no write access. The consumer grants its own deployment role `s3:PutObject` and `s3:DeleteObject` on `site.bucket` and `cloudfront:CreateInvalidation` on `site.distribution`. |
| Viewers | HTTP is redirected to HTTPS; the minimum viewer protocol is `TLSv1.2_2021`; HTTP/2 and HTTP/3. |
| Certificate | Required. A missing or `None` certificate raises `ValueError` naming `certificate` before any resource is created. The certificate must cover every domain name (CDK cannot check an imported one) and must live in `us-east-1`, which CloudFront requires. |
| Hosted zone and names | Both required. A name must be a literal lower case host name (a CDK token is refused): wildcards, trailing dots, blanks, paths and duplicates raise, and a name outside the zone (including a look alike suffix such as `badexample.com`) raises. |
| SPA | `spa=False` by default: no custom error response, so a missing asset stays a real 403 or 404. `spa=True` maps 403 and 404 to `/<default_root_object>` with status 200 and caches that error for 10 seconds. |
| Removal | `RETAIN` by default. `RemovalPolicy.DESTROY` is an explicit opt in and the bucket must then be empty to delete; the construct never auto deletes objects. |
| Cache | `cache_policy` and `response_headers_policy` are parameters; the CloudFront default applies when omitted. |
| Logical ids | `Bucket`, `Distribution` and, per name, `Alias<name>` and `AliasV6<name>` where the name has `.` and `-` replaced by `Dot` and `Dash`. They do not depend on the order of `domain_names`. |

## Deliberately open

| What | Why it is safe |
|---|---|
| The bucket policy contains a `Deny` statement with principal `*` for `aws:SecureTransport = false` | A deny on every principal over plain HTTP. It can only remove access, never grant it. |
| The distribution is reachable by anyone on the internet | That is the product: a public web client. Access to the origin is not public. |
| The `Allow` statement names a service principal | Scoped by `AWS:SourceArn` to this distribution, so another distribution in the account, or another account, cannot read the bucket. |

## Not covered

- Access logs for the bucket and the distribution are not enabled: both need a logging bucket the consumer owns.
- No web application firewall and no geo restriction.
- Deploying the assets, and any invalidation, belong to the consumer's pipeline.
- A domain that already has a record in the zone makes the deploy fail rather than overwrite it. Remove or import
  the old record first; the construct never takes over a name silently.
- The DNS records are created in the same stack as the distribution, so deleting the site deletes its records and no
  dangling record is left behind.

## Cost drivers

Read on 2026-12-10 from the public AWS pricing files (`b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/<service>`),
USD. Rates differ by region; check yours before relying on them.

| Item | Rate | Status |
|---|---|---|
| S3 Standard storage, EU (Ireland), first 50 TB | $0.023 per GB per month | verified (`s3` file) |
| Route 53 standard queries, first billion per month | $0.40 per million | verified (`route53` file) |
| Route 53 hosted zone | no labelled line in the file | not verified |
| CloudFront data transfer out and HTTPS requests | no line in the file (it lists only Lambda@Edge and Origin Shield) | not verified |
| ACM public certificate | no charge documented in the pricing files | not verified |

The drivers are data transfer out and request count at the edge, which grow with traffic and not with this
construct. Cap exposure with a budget alarm in the account; the construct does not set one. A viewer that hammers the
site raises the bill, since there is no firewall or rate limit (see Not covered).

## Verification (the owner runs these)

Replace the placeholders. The construct adds no identity policy, so the new grant is the bucket policy. The checks
read the bucket's public access settings and policy, then try the origin directly.

```bash
BUCKET=<bucket name>
aws s3api get-public-access-block --bucket "$BUCKET" \
  --query 'PublicAccessBlockConfiguration'                      # all four values must be true
aws s3api get-bucket-policy --bucket "$BUCKET" --query Policy --output text | python3 -m json.tool
# expect: one Allow for Service cloudfront.amazonaws.com with an AWS:SourceArn condition, and one Deny for aws:SecureTransport=false

curl -sI "https://$BUCKET.s3.<region>.amazonaws.com/index.html" | head -1   # expect HTTP/1.1 403
curl -sI "http://www.example.com/" | head -3                                 # expect 301 and a https Location
curl -sI "https://www.example.com/" | head -1                                # expect 200
```

IAM simulation for a deployment role: it must be allowed to write and not to change the bucket policy.

```bash
aws iam simulate-principal-policy --policy-source-arn <deployment role arn> \
  --resource-arns "arn:aws:s3:::$BUCKET/*" --action-names s3:PutObject s3:DeleteObject \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table      # expect allowed

aws iam simulate-principal-policy --policy-source-arn <deployment role arn> \
  --resource-arns "arn:aws:s3:::$BUCKET" --action-names s3:PutBucketPolicy s3:PutBucketPublicAccessBlock \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table      # expect implicitDeny
```

An `allowed` result for either of the last two actions is a defect in the consumer's role, not in this construct.
