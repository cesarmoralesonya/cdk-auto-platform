## 1. Tests first

- [x] 1.1 Failing tests for the five requirements; verify each fails for the right reason (unexpected keyword argument, or the missing refusal), and that the default snapshot tests pass on unchanged source
- [x] 1.2 Fixture that mirrors the measured product shape: functions imported from literal ARNs, construct id `Default`, kinds `Errors` and `Throttles`, ids, names and descriptions as the product, `dashboard=False`, a product dashboard with id `dashboard` and the three product alarms `api-5xx`, `passphrase-spray`, `api-latency`; verify its alarm logical ids equal those of the same alarms created directly in the stack

## 2. Implementation

- [x] 2.1 `alarm_description` with validation inside `_plan` (depends: 1.1); verify the description scenarios pass and a refusal leaves no alarm in the tree
- [x] 2.2 `dashboard` flag, `dashboard=None`, the `Dashboard` id released, `dashboard_name` refused with it (depends: 1.1); verify the dashboard scenarios pass
- [x] 2.3 `no_alarms_reason` with its refusals, the warning annotation, the metadata and the attribute; `alarm_kinds=[]` message names it (depends: 2.1, 2.2); verify the no-alarms scenarios and that `Annotations.from_stack` holds the reason
- [x] 2.4 Removed, not built: the refusal of an alarm id `Default` under the construct id `Default` was dropped because origin/main accepts that configuration (logical id `Resource`) and a refusal would break the rule that defaults keep 2.5.0 behaviour; a test pins the 2.5.0 behaviour instead (see the Log)
- [x] 2.5 Tests that pin the caveats: construct id `Default` adds no segment, imported by name is keyed by construct id, imported by literal ARN has a literal dimension (depends: 1.2); verify they pass on the unchanged keying code

## 3. Documentation

- [x] 3.1 `docs/lambda-observability.md`: each new option and default, the adoption recipe (construct id `Default`, literal ARNs, `dashboard=False`), the caveats of decision 5 and edge cases 2, 4 and 9, and the 1024 character limit with its source and read date; verify every option and caveat is named and no new number lacks a unit and a source

## 4. Verify

- [x] 4.1 Default equality: synthesise the fixture with no new option and with each at its default; verify zero differences against `lambda_observability_2_4_0.json`
- [x] 4.2 aws-cdk-lib matrix: run the fixture and the whole suite on 2.235.1 and on 2.278.0; verify the two templates are equal for the fixture and the suite passes on both
- [x] 4.3 Compare the `Tags` property, `AlarmActions` and `TreatMissingData` of the fixture alarms with the same alarms created directly in the stack; verify no difference
- [x] 4.4 `openspec validate add-lambda-observability-output-parity --strict --no-interactive` and `openspec validate --all --strict`; verify both are clean
- [x] 4.5 Corner case and security reports under `corner-cases/` and `security/` for 2.1 to 2.5; verify each records PASS

## 5. Release and adoption

- [x] 5.1 Owner approves the design; verify the answers to the open questions are written in the Log
- [x] 5.2 Minor release 2.6.0 by the workflow, shared with `add-domain-events-construct-path`; verify the version appears on PyPI (tag 2.6.0, PyPI lists 2.6.0, read 2026-12-11)
- [ ] 5.3 Fill the Log, merge and archive; verify `openspec validate --all --strict` passes (open: merged and released, but the archive waits for 5.4, because an archive must not hide an open task)
- [ ] 5.4 (open: owner step in tx-platform, not verifiable from this repository) Hand over to tx-platform: pin the release and run its `Infra Diff`; verify no alarm or dashboard replacement. Step 5 (`adopt-lambda-observability`) of tx-platform stays unticked until this pin exists
