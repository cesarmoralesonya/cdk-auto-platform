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

Empty until the work starts; each task writes what it taught that this design did not say.
