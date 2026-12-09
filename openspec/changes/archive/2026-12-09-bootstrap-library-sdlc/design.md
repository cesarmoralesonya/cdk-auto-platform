## Decisions

- **Assertions use `aws_cdk.assertions.Template`**, already part of `aws-cdk-lib`. Rejected: a snapshot plugin, a new
  dependency for a few lines.
- **Python 3.12 in CI.** The library asserts `isinstance` against runtime checkable Protocols with data members, which
  3.11 refuses (see the consumer's `python-env` note).

- **A stored expectation, not a plugin.** `tests/helpers.py` writes and compares JSON under `tests/snapshots/`;
  `UPDATE_SNAPSHOTS=1` regenerates it and the diff is reviewed. Only the construct's own resource is pinned (for
  example `AWS::ECS::Cluster`), so a CDK upgrade that changes a VPC fixture cannot move the snapshot. Rejected:
  snapshotting the whole template, which would fail on every `aws-cdk-lib` release for reasons unrelated to the
  construct.
- **`requirements-dev.in`, not `requirements.txt`.** The repository ignores `requirements.txt` and keeps `.in` files, so
  the dev list follows that convention and CI installs it with `pip install -r`.
- **`openspec validate --all --strict` with the version pinned** (`@fission-ai/openspec@2.3.0`). It covers the changed
  change and fails on error, at the price that a broken in-flight change blocks every pull request until fixed.
  Rejected: diffing for the changed folder, which needs a base sha that differs between push and pull request events.

## Log

- `build.yml` triggers only for pushes and pull requests with base `main` or `develop`. A pull request stacked on
  another branch gets no CI run, so evidence for a stacked task is local until the base is `main`.
- `FederatedDns` does a hosted zone lookup that needs AWS credentials and a context cache. The databases smoke test
  passes the two zones as plain objects instead, which works because `Databases` only reads `main_zone` and
  `private_zone`.
- `PathConfig._REPO_ROOT` is frozen from `os.getcwd()` at import time and `Code.from_asset` paths are relative, and the
  jsii process resolves them against its own working directory, not Python's. The monitoring smoke test patches
  `PathConfig._REPO_ROOT` and redirects `Code.from_asset` into `tmp_path`. Any construct that reads files by relative
  path needs the same treatment in its test.
- `ApplicationMonitoring` still uses the `PYTHON_3_8` Lambda runtime and `SecretValue.plain_text`, which CDK reports as
  deprecated. Changing either alters synthesised output, so it is a breaking change and out of scope here.
- The suite was run locally on Python 3.13 only. The 3.12 run in CI is the evidence for the pinned interpreter.
