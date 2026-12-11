## 1. Tests first

- [ ] 1.1 Failing tests for the three requirements; verify they fail for the right reason
- [ ] 1.2 Record the alarm kinds, ids and names of iden-q's `observability_stack` in the Log; verify each is expressible

## 2. Implementation

- [ ] 2.1 Alarm kind list with validation (depends: 1.1); verify the kind scenarios pass
- [ ] 2.2 Construct ids and the name function with the collision rule (depends: 2.1); verify the name scenarios pass
- [ ] 2.3 Document the options (depends: 2.2); verify the document names every option and its default

## 3. Verify

- [ ] 3.1 `openspec validate add-lambda-observability-options --strict --no-interactive` passes; verify the output is clean
- [ ] 3.2 Synthesise the fixture with no options and compare with 2.4.0; verify zero differences
- [ ] 3.3 Corner case and security reports committed; verify both record PASS

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes
