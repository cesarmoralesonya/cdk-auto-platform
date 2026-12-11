## Why

Every Lambda image built with the repository root as its context hashes the whole repository, so one edited file changes every image's hash and every deploy rebuilds all of them (27 images in the product that found it). `LambdaPug` has an `exclude` parameter but nothing derives the list. Pattern P3.

## What Changes

- `lambda_context_exclusions(dockerfile, root)` reads the Dockerfile's `COPY` and `ADD` sources and returns the exclusion patterns that keep everything else out of the asset hash.
- A Dockerfile that copies the whole context (`COPY . .`) returns no exclusions and the docstring says why.
- Additive; `LambdaPug.exclude` is unchanged.

## Out of scope

- A pipeline that decides which stacks to deploy: CloudFormation already deploys selectively once hashes are right.
- A Docker layer cache for Lambda images (measured and rejected elsewhere in the estate).
- Migrating iden-q or xtellaris to the construct: each product adopts it in its own change after the release.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.

## Consumer risk

Additive. The one risk is a wrong exclusion that leaves a needed file out of the image, which fails the build loudly, not silently. Contained by a test that every source the Dockerfile names is still included.
