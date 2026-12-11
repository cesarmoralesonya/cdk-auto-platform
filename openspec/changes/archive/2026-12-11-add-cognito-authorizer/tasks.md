## 1. Tests first

- [x] 1.1 Failing tests for the four requirements including the missing pool negative test; verify they fail for the right reason

## 2. Implementation

- [x] 2.1 Pug with params, validation and the strategy implementation (depends: 1.1); verify the scenarios pass
- [x] 2.2 Docs with the cost at one million users and the not verified token lifetimes (depends: 2.1); verify each figure cites its source
  - The cost figures cite the Cognito pricing page and `02-nonfunctional.md`; token lifetimes, the Cognito cache limit and the per API authorizer quota are listed as not verified.

## 3. Verify

- [x] 3.1 `openspec validate add-cognito-authorizer --strict --no-interactive` passes; verify the command output is clean
- [x] 3.2 Run `cdk synth` of the test fixture and compare the template with the previous version; verify the diff is only the new resources
  - Checked against the same API with a stub strategy: the new resource is one `AWS::ApiGateway::Authorizer`; the deployment hash changes by design and the methods move from the stub's IAM type to `COGNITO_USER_POOLS`. There is no earlier version of the pug to compare against.
- [x] 3.3 Write the IAM simulation commands for any new grant (the owner runs them); verify each lists the allowed actions and one denied
  - The pug adds no IAM role, policy or Lambda permission (checked on the synthesised template), so there is no grant to simulate and no command to write.

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI and the README roadmap is ticked
  - Open: the version commit shows the bump ran, but the PyPI listing and the README roadmap cannot be checked from this environment (no PyPI access, and `README.md` has no roadmap section on main). Checked by the owner.
- [x] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes after the archive
