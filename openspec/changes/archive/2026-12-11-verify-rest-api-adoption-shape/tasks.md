## 1. Measure

- [x] 1.1 Synthesise the product `ApiGatewayStack` for dev and prod with aws-cdk-lib 2.253.0 and library 2.7.0; verify 0 permissions and the authorizer properties are read from the template, not from the source
- [x] 1.2 Build the library equivalent with token ARN functions in both modes; verify the permission count and the authorizer properties

## 2. Tests first

- [x] 2.1 `tests/rest_api/test_adoption_shape.py` (14 tests, including the literal ARN contrast and the unskipped token ARN); verify it passes on the unchanged source (the behaviour exists)
- [x] 2.2 Mutation: replace the token ARN by a literal ARN; verify the permission tests fail for the right reason (a permission appears)

## 3. Docs

- [x] 3.1 `docs/rest-api.md` and `docs/lambda-authorizer.md`; verify every figure has a unit and a source and the CloudFormation acceptance limit is stated

## 4. Findings

- [x] 4.1 `findings.md` lists every other difference with its measured source; verify each row names a file or a template path

## 5. Verify

- [x] 5.1 The whole suite on aws-cdk-lib 2.253.0; verify green
- [x] 5.2 `openspec validate verify-rest-api-adoption-shape --strict --no-interactive` and `openspec validate --all --strict`; verify clean
- [x] 5.3 (8 corner case reports and 8 security verdicts, all PASS, produced by the independent agents of the parent session and committed in 009099f) Corner case and security reports under `corner-cases/` and `security/`; verify each records a verdict and that the agents actually ran
- [x] 5.4 CI green on the head of the pull request, including the reports commit (checked on the head of the merge, which only ticks these boxes)

## 6. Close

- [x] 6.1 (done in `iden-q-tx-platform` by pull request 520, rows 8 and the follow-up table) Correct the program row 8 and library follow-up rows: permission collapse is not needed, the blockers are F4 to F9; verify the next library change is chosen from `findings.md`
- [x] 6.2 Squash merge (pull request 70) after 5.3 and 5.4; no version bump and no release in this change
