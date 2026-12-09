## Why

The library has no tests directory and no OpenSpec configuration, yet every consumer pins it and a changed construct
changes their CloudFormation. The components planned next (tables, serverless blueprint) need a place to prove that
their synthesised output does not move.

## What Changes

- `tests/` with pytest, and a CI step in `build.yml` that runs it.
- A synth snapshot helper: build a stack from a construct, return the template, compare against a stored expectation.
- `openspec/config.yaml` (added with this change) and its validation in CI.

## Out of scope

- Tests for the existing ECS, RDS or monitoring constructs beyond one smoke test each to prove the harness works.
- Changing the release or bump flow.

## Consumer risk

None: no construct changes.
