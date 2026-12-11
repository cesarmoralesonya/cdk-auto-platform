## Context

Only the resource types of xtellaris's stack were read (CloudFront, S3, Route 53). The first task reads it fully before the requirements are final. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. The origin bucket is private and reached only by the distribution

Rejected: A public website bucket: it exposes the bucket directly and bypasses the distribution's controls.

### 2. The certificate is required

Rejected: Optional HTTPS: a site served over the default domain with no certificate is a different product.

### 3. SPA error responses are a parameter

Rejected: Always rewriting 404 to the index: it hides real missing assets for sites that are not single page applications.

## Threat model

Assets: the served client and the bucket. Information disclosure: a public bucket (blocked and asserted). Tampering: write access to the bucket is the deployment role's only. Spoofing: DNS takeover of the record (the record is created, never left dangling by the construct). Denial: cache and egress cost (documented).

Checklist sections that apply: infrastructure, cryptography, cost and denial of service.

## Operations

Observable: distribution 5xx rate through the account's metrics. Rollback: revert the version. Post check: the site answers over HTTPS and the bucket URL answers 403.

## Migration plan

1. Read the source and finalise the requirements (task 1.1).
2. Land the package (one pull request).
3. Publish a minor version.

## Risks and trade-offs

CloudFront behaviours differ by site. Mitigation: only what both a SPA and a static site need is in; cache rules are parameters.

## Open questions

None that change what is built.

## Log

### 1.1 Not done: xtellaris `web_ingress` could not be read

The repository of xtellaris is outside the access of the session that built this change, and the owner decided it is
read only (Q10, Q12). So the 174 lines were not read and no item was marked in or out from the source. The scope of
the package comes from the spec, from `03-architecture-fit.md` (reusable: CloudFront, S3 origin, Route 53 record;
product specific: the domain and the cache rules) and from this design. Task 1.1 stays open for the owner or a session
with read access to compare the package against the source and list anything generic that is missing.

### 1.2 and 2.1

- Only the viewer facing and origin facing behaviour the spec names is in. Cache and response header policies are
  pass through parameters, so a product keeps its own rules.
- The origin uses an origin access control, not the legacy origin access identity: the bucket policy then names the
  service principal `cloudfront.amazonaws.com` and conditions on the distribution ARN, so no wildcard principal is
  ever allowed. The `Deny` statement for plain HTTP (added by TLS enforcement) does use principal `*`; that is a
  deliberate, deny only statement (see `docs/static-site.md`, "Deliberately open").
- The hosted zone and at least one domain name are required, in the same spirit as decision 2: a distribution with
  aliases and no record, or a record with no matching alias, is a dangling name. A name outside the zone, a wildcard,
  a trailing dot, a duplicate and a name that is a CDK token all raise naming `domain_names`.
- Records are created per name with ids built from the name, so reordering the list does not change a logical id.
- `spa` must be a real boolean: a truthy string would otherwise switch on error rewriting by accident.
- The SPA error response is cached for 10 seconds so a deploy that adds the missing page is visible quickly.
- The bucket is encrypted with S3 managed keys only. A customer managed key would need a key policy for the
  distribution; it is not offered.

### 2.2

The pricing files list S3 storage and Route 53 queries but not CloudFront transfer or requests, the Route 53 hosted
zone fee (unlabelled) or ACM. Those rows are marked not verified in `docs/static-site.md`; no figure was invented.

### 3.2

The `cdk` command line is not installed in the build session, so the comparison used the same synthesis through
`App` and `Template` in Python. A stack holding an existing construct (`SplitKey`) synthesised on `origin/main` and on
this branch gives byte identical templates; adding `StaticSite` to it changes no existing resource and adds only a
bucket, a bucket policy, a distribution, an origin access control and two record sets.

### 3.3

The construct creates no identity policy; its one new grant is the bucket policy. The checks (public access block,
bucket policy, a direct request to the bucket returning 403, and a simulation showing a deployment role can write but
cannot change the bucket policy) are in `docs/static-site.md`. The owner runs them against a deployed stack.

### 4.1 and 4.2

Not done in this change. The release is the owner's, and the README has no roadmap section to tick. The Log is filled
as far as the work went; archiving happens after merge.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 37, commit `e9fc367`.
- Release: shipped in `Version updated from 2.0.1 to 2.1.0` (commit `d1d722c`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder; none is invented here.
- This supersedes the earlier 4.1 and 4.2 section: the release ran and the archive is done here.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
