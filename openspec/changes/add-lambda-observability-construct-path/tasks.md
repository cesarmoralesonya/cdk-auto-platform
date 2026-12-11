## 1. Tests first

- [x] 1.1 Generate `tests/snapshots/lambda_observability_2_6_0_paths.json` from the unchanged 2.6.0 source (path metadata on, every default, `alarm_topic`, dashboard) before any implementation; verify it is reviewed and that the default tests pass on unchanged source
- [x] 1.2 Failing tests for the six requirements; verify each fails for the right reason (unexpected keyword argument, or the missing refusal)
- [x] 1.3 Product fixture from the measured pair (id `Default`, literal ARN function, `alarm_kinds`, `alarm_ids`, `alarm_name`, `alarm_description`, `dashboard=False`); verify the library path with `hand_built` equals `S/jwt-authorizer-errors/Resource` and the logical id equals the nested one
- [x] 1.4 Reference fixture: the same alarms and the dashboard built directly in a stack; verify their `Metadata` paths equal the library's with `hand_built`

## 2. Implementation

- [x] 2.1 `LambdaObservabilityConstructPath`, the `construct_path` argument and its validation before any child is created (depends: 1.2); verify the unknown value scenarios pass and a refusal leaves no child
- [x] 2.2 Move the path aspect and the collision validation of `DomainEvents` to one internal module with the construct class in the message, only if the owner answers G3 with A (depends: 1.1); verify the `DomainEvents` snapshots, messages and tests are unchanged
- [x] 2.3 The aspect for the alarms and the dashboard, rewriting only an existing path and including resources added later, attached only with `hand_built` (depends: 2.1, 2.2); verify the path scenarios, the no metadata scenario and the default no new node scenario pass
- [x] 2.4 The collision validation: sibling, hand built alarm and second instance (depends: 2.3); verify the collision scenarios pass and the quiet no metadata case
- [x] 2.5 Export `LambdaObservabilityConstructPath` from `cdk_auto_platform.packages.lambda_observability` (depends: 2.1); verify the import in a test
- [x] 2.6 Docs in `docs/lambda-observability.md`: the option and default, the adoption recipe (`Default` plus `hand_built`), the dashboard rule, the two instance rule, the meaning of the Analytics string being out of scope; verify every option is named and every number has a unit and a source

## 3. Verify

- [x] 3.1 Default equality: the fixture with no option, with `"nested"`, and with each 2.6.0 option at its default; verify zero differences against the golden file
- [x] 3.2 Every resource compared with and without `hand_built` after removing `Metadata`; verify equal, and the logical ids equal with construct id `Default` and with another id
- [x] 3.3 `openspec validate add-lambda-observability-construct-path --strict --no-interactive` and `openspec validate --all --strict`; verify both are clean
- [ ] 3.4 (corner-cases/ holds 16 PASS corner case reports and security/ holds 16 PASS security verdicts, lens appsec, produced by independent agents and bound to tree 8705b038; left unticked because this task is the review itself and the parent session ticks it after the merge review) Corner case and security reports under `corner-cases/` and `security/` for 2.1 to 2.4; verify each records PASS and that the reviewer agents actually ran

## 4. Cross checks

- [ ] 4.1 (open: three unrelated tests fail on 2.235.1 on unchanged main, see the Log) The whole suite and the fixtures on aws-cdk-lib 2.235.1 and 2.278.0; verify the fixture templates are equal and the suite passes on both
- [x] 4.2 Compare the `DomainEvents` templates of the 2.6.0 snapshot before and after task 2.2; verify byte equal
- [x] 4.3 Compare the library alarm path and logical id with the product pair in the Context; verify they equal for the measured function

## 5. Release and adoption

- [x] 5.1 Owner approves the design; verify the answers to G1 to G7 are written in the Log
- [x] 5.2 (evidence: tag 2.7.0 exists, `__version__` was 2.6.0 before the bump, PyPI lists 2.7.0, read 2026-12-11; the bump commit e45560f was made by the workflow and tag 2.7.0 points at it) One minor release shared with the other pending changes, by the workflow and run by the owner; verify the version appears on PyPI and that this change did not bump `__version__`
- [ ] 5.3 (waits for 5.4: archive only after the hand over) Fill the Log, merge and archive; verify `openspec validate --all --strict` passes
- [ ] 5.4 (owner step in tx-platform, not done by this repository) Hand over to tx-platform: pin the release, set `construct_path="hand_built"`, run `scripts/infra_diff.py` with the empty allowlist; verify no path difference remains (the `CDKMetadata` Analytics string stays the product's decision)
