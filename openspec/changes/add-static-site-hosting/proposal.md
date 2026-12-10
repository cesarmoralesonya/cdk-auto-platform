## Why

xtellaris serves its web client from a CloudFront distribution over an S3 bucket with a Route 53 record, in 174 lines. Any product with a web client writes the same. The owner asked for everything reusable of both products to move to the library.

Provenance: C1 (S1), Q1; xtellaris `web_ingress`. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `packages/static_site`: a private bucket with public access blocked, TLS enforced and encryption, a distribution that redirects HTTP to HTTPS, SPA error responses as a parameter and an alias record.
- A certificate reference is required.
- Ids and names from parameters.

## Capabilities

### New Capabilities
- `static-site-hosting`: a private bucket behind a CDN with a DNS record, for serving a web client

### Modified Capabilities
None.

## Out of scope

- Publishing the built assets.
- A web application firewall.
- The domain and cache rules of any product.
- Client frameworks: no reference architecture for clients exists (`architecture-fit`); this is infrastructure only.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive. Reading task 1.1 may show that part of xtellaris's stack is product specific; that part is left out and listed in the Log.

## Depends on

`add-serverless-stack-layout`.

Ready: yes
