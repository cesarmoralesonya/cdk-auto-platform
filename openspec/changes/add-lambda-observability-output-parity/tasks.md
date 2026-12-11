## 1. Tests first

- [ ] 1.1 Failing tests for the five requirements; verify each fails for the right reason (unexpected keyword argument, or the missing refusal), and that the default snapshot tests pass on unchanged source
- [ ] 1.2 Fixture that mirrors the measured product shape: functions imported from literal ARNs, construct id `Default`, kinds `Errors` and `Throttles`, ids, names and descriptions as the product, `dashboard=False`, a product dashboard with id `dashboard` and the three product alarms `api-5xx`, `passphrase-spray`, `api-latency`; verify its alarm logical ids equal those of the same alarms created directly in the stack

## 2. Implementation

- [ ] 2.1 `alarm_description` with validation inside `_plan` (depends: 1.1); verify the description scenarios pass and a refusal leaves no alarm in the tree
- [ ] 2.2 `dashboard` flag, `dashboard=None`, the `Dashboard` id released, `dashboard_name` refused with it (depends: 1.1); verify the dashboard scenarios pass
- [ ] 2.3 `no_alarms_reason` with its refusals, the warning annotation, the metadata and the attribute; `alarm_kinds=[]` message names it (depends: 2.1, 2.2); verify the no-alarms scenarios and that `Annotations.from_stack` holds the reason
- [ ] 2.4 Refuse an alarm id that leaves an empty logical id (`Default` under `Default`) with a clear message (depends: 1.1); verify it raises before any alarm exists
- [ ] 2.5 Tests that pin the caveats: construct id `Default` adds no segment, imported by name is keyed by construct id, imported by literal ARN has a literal dimension (depends: 1.2); verify they pass on the unchanged keying code

## 3. Documentation

- [ ] 3.1 `docs/lambda-observability.md`: each new option and default, the adoption recipe (construct id `Default`, literal ARNs, `dashboard=False`), the caveats of decision 5 and edge cases 2, 4 and 9, and the 1024 character limit with its source and read date; verify every option and caveat is named and no new number lacks a unit and a source

## 4. Verify

- [ ] 4.1 Default equality: synthesise the fixture with no new option and with each at its default; verify zero differences against `lambda_observability_2_4_0.json`
- [ ] 4.2 aws-cdk-lib matrix: run the fixture and the whole suite on 2.235.1 and on 2.278.0; verify the two templates are equal for the fixture and the suite passes on both
- [ ] 4.3 Compare the `Tags` property, `AlarmActions` and `TreatMissingData` of the fixture alarms with the same alarms created directly in the stack; verify no difference
- [ ] 4.4 `openspec validate add-lambda-observability-output-parity --strict --no-interactive` and `openspec validate --all --strict`; verify both are clean
- [ ] 4.5 Corner case and security reports under `corner-cases/` and `security/` for 2.1 to 2.5; verify each records PASS

## 5. Release and adoption

- [ ] 5.1 Owner approves the design; verify the answers to the open questions are written in the Log
- [ ] 5.2 Minor release 2.6.0 by the workflow, shared with `add-domain-events-construct-path`; verify the version appears on PyPI
- [ ] 5.3 Fill the Log, merge and archive; verify `openspec validate --all --strict` passes
- [ ] 5.4 Hand over to tx-platform: pin the release and run its `Infra Diff`; verify no alarm or dashboard replacement. Step 5 (`adopt-lambda-observability`) of tx-platform stays unticked until this pin exists
