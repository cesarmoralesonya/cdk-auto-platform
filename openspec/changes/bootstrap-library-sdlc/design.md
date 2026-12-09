## Decisions

- **Assertions use `aws_cdk.assertions.Template`**, already part of `aws-cdk-lib`. Rejected: a snapshot plugin, a new
  dependency for a few lines.
- **Python 3.12 in CI.** The library asserts `isinstance` against runtime checkable Protocols with data members, which
  3.11 refuses (see the consumer's `python-env` note).

## Log

(empty until the work starts)
