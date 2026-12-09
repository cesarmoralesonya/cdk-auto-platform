## Decisions

- **The mode is required, with no default.** Rejected: defaulting to multi, which would make the lock silent.
- **Opt in.** A serverless tenant without a blueprint keeps working, so existing consumers do not break on upgrade.
- **The blueprint carries intent only.** Construct creation stays in the components of
  `add-dynamodb-table-components`.

## Log

- One pull request carried tests, implementation, docs and the gate reports: a tests-only pull request is red in CI,
  and the session could push to a single branch.
- The first corner case review blocked on three gaps the plan did not name: `tables` was not validated (a bare string
  became a tuple of characters), a missing mode raised `TypeError` instead of the `ValueError` the scenario requires
  (fixed with a `None` default that raises), and duplicate table names were accepted.
- `TenantBase` also refuses a blueprint on a non serverless tenant and one that is not a `ServerlessBlueprint`. The
  blueprint check runs before the VPC checks so its message is the one a caller sees.
- The "synth unchanged" scenario reduces to a serverless tenant without a blueprint still constructing: `TenantBase`
  synthesises nothing. A real consumer synth diff was not run.
- The guard hooks want one corner case report and one security verdict per ticked task id, and a `Quality gate:` line
  that ends at the closing parenthesis. Run the corner case gate before the security gate, not in parallel.
- Released as 1.2.0 (minor) with the Create Release workflow after the merge; the PyPI JSON API lists 1.2.0 (wheel and sdist, uploaded 2026-12-09 15:46 UTC) as the latest version. The published wheel was not installed or imported.
- Quality tools (crapper, dryer, mutator) and security scanners (bandit, detect-secrets, semgrep, pip-audit) were not
  installed, so those gates did not run.
