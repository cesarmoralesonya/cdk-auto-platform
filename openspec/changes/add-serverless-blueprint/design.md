## Decisions

- **The mode is required, with no default.** Rejected: defaulting to multi, which would make the lock silent.
- **Opt in.** A serverless tenant without a blueprint keeps working, so existing consumers do not break on upgrade.
- **The blueprint carries intent only.** Construct creation stays in the components of
  `add-dynamodb-table-components`.

## Log

(empty until the work starts)
