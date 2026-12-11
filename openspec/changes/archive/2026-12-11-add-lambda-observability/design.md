## Context

From the discovery in the marketplace repository (`docs/discovery/iac-capability`), validated at Gate A on 2026-12-09.

## Decisions

### 1. Three alarms per function

Rejected: One composite alarm. A composite costs five times a standard alarm and hides which signal fired.

### 2. Missing data treated as not breaching

Rejected: Treat missing as breaching. A function that is simply not invoked would page.

### 3. Alarms live in a separate stack of the consumer

Rejected: Alarms in the function's stack. 81 alarms would push a function stack toward the 500 resource template limit.

## Threat model

Information disclosure: alarm names and the dashboard show function names, which are not secrets. Denial: alarm actions on a topic the consumer controls. No data plane access is granted by the construct.

## Operations

Observability is the feature. Failure mode: an empty list or duplicate function names raise at synth (ambiguous). Rollback: remove the construct; alarms are deleted by CloudFormation.

## Log

Each task writes what it taught that this design did not say.

- 1.1, 2.1: `fn.function_name` is a token even when a name is set, so the duplicate check reads the name from the
  underlying CloudFormation resource and falls back to the construct id. Alarm dimensions are therefore references,
  not literals, in the synthesised template.
- 2.1: a function does not expose its timeout once imported, so the duration alarm needs an explicit `timeouts`
  entry (keyed by name, or construct id when unnamed) and raises without it, in line with failing closed.
- 3.2: the CloudWatch quotas pages (cloudwatch_limits and cw_region) list 200 Metrics Insights alarms and 15,000
  PromQL alarms per Region and no row for standard alarms or dashboards. The standard alarm quota is therefore not
  confirmed against the documentation; the docs tell the consumer to read it in Service Quotas.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 23, commit `e6b5440`.
- Release: shipped in `Version updated from 1.2.0 to 2.0.0` (commit `ed94b6a`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- Corner case and security reports exist under `corner-cases/` and `security/` (retroactive, PR 29, commit aba26b6); they state that they are not the official gate.
- Task 3.2 stays ticked as recorded: the standard alarm quota was not confirmed against the documentation, and the docs tell the consumer to read it in Service Quotas. That limit is unchanged by closing the folder.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
