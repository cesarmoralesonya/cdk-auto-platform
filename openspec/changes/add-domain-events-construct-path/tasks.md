## 1. Tests first

- [x] 1.1 Failing tests for the six requirements; verify each fails for the right reason (unexpected keyword argument, or the missing refusal), and that the default snapshot tests pass on unchanged source
- [x] 1.2 Fixture from the measured pairs in the Log (six row types, four producer domains in one stack, each with a distinct topic id); verify the library paths with the stated construct ids and `hand_built` equal the product paths, row by row
- [x] 1.3 Reference fixture: a hand built stack of the same topic, queues, policies, subscriptions and alarm; verify its `Metadata` paths equal the library's with `hand_built`

## 2. Implementation

- [x] 2.1 `DomainEventsConstructPath`, the `construct_path` argument and its validation (depends: 1.1); verify the unknown value scenarios pass
- [x] 2.2 The path aspect, rewriting only an existing path and including resources added later (depends: 2.1); verify the path scenarios and the no metadata scenario pass; the default construct ids give the nested 2.5.0 child ids
- [x] 2.3 The collision validations: sibling and second instance (depends: 2.2); verify the collision scenarios pass
- [x] 2.4 `topic_construct_id` and `ConsumerSpec.construct_ids` with the pin rules and the uniqueness checks (depends: 1.2); verify the construct id scenarios pass, including a refusal for each missing pin
- [ ] 2.5 (open: code and tests exist, but the independent security verdict is BLOCK until the owner records the IAM simulation of the wide grant against the dev and prod function roles, task 4.1) `poller_grant` using `queue.grant_consume_messages` for the wide value, only if the owner chooses A (depends: 1.1); verify the grant scenarios pass, including the key case with no duplicate decrypt statement
- [x] 2.6 Docs in `docs/domain-events.md`: each option and default, the premise of E7 and the owner's answer, the mapping caveat, the removal of the flag in the hardening pull request; verify every option is named and every number has a unit and a source

## 3. Verify

- [x] 3.1 Default equality: synthesise the fixture with no option and with each at its default; verify zero differences against the 2.5.0 template
- [x] 3.2 Every resource compared with and without `hand_built` after removing `Metadata`; verify equal, and logical ids equal with and without pins
- [x] 3.3 `openspec validate add-domain-events-construct-path --strict --no-interactive` and `openspec validate --all --strict`; verify both are clean
- [ ] 3.4 (open: the independent reviewer agents ltzvf-engineering:corner-case-hunter and security-reviewer were not available in the build session, so no report exists) Corner case and security reports under `corner-cases/` and `security/` for 2.1 to 2.5; verify each records PASS

## 4. Cross checks

- [ ] 4.1 (open, run by the owner; the commands are in `docs/domain-events.md`) Rerun the IAM simulation of `docs/domain-events.md` for both `poller_grant` values (commands written, run by the owner); verify the expected allowed and denied rows
- [x] 4.2 The whole suite and the fixture on aws-cdk-lib 2.235.1 and 2.278.0; verify the two templates equal
- [ ] 4.3 (open: the product template is not in this repository; the equality against `queue.grant_consume_messages` of a hand built queue is tested, the product's own `Statement[1].Action` is for the parent session to compare) Compare the product `Statement[1].Action` of the 16 role policies with the library output under A; verify equal, same order
- [x] 4.4 Read the AWS managed policy `AWSLambdaSQSQueueExecutionRole` and the Lambda with SQS permissions page; record which actions the poller needs and the read date; verify the claim about the two actions is stated with its source

## 5. Release and adoption

- [x] 5.1 Owner approves the design; verify the answers to the open questions are written in the Log
- [x] 5.2 One minor release, 2.6.0, shared with `add-lambda-observability-output-parity`, by the workflow; verify the version appears on PyPI (tag 2.6.0, PyPI lists 2.6.0, read 2026-12-11)
- [ ] 5.3 (open: merged and released, but not archived while 2.5, 3.4, 4.1, 4.3 and 5.4 are open) Fill the Log, merge and archive; verify `openspec validate --all --strict` passes
- [ ] 5.4 (open: owner step in tx-platform, not verifiable from this repository) Hand over to tx-platform: pin the release, run the `Infra Diff`; verify no path, policy or resource difference remains. Step 6 (`adopt-domain-events-package`) stays unticked until that pin exists
