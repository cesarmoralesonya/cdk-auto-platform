## 1. Tests first

- [x] 1.1 Failing tests for the three requirements; verify they fail for the right reason
  - 36 of the 39 new tests failed with `TypeError ... unexpected keyword argument` on the three options; the 3 that pass are the default snapshot checks, captured from the unchanged 2.4.0 source.
- [x] 1.2 Record the alarm kinds, ids and names of iden-q's `observability_stack` in the Log; verify each is expressible
  - Read from `iden-q/iden-q-tx-platform` `server/aws/cdk/stacks/observability_stack/infrastructure.py` (commit 71ec590). Kinds, ids and names are expressible; the whole alarm is not, see the Log of design.md.

## 2. Implementation

- [x] 2.1 Alarm kind list with validation (depends: 1.1); verify the kind scenarios pass
- [x] 2.2 Construct ids and the name function with the collision rule (depends: 2.1); verify the name scenarios pass
- [x] 2.3 Document the options (depends: 2.2); verify the document names every option and its default

## 3. Verify

- [x] 3.1 `openspec validate add-lambda-observability-options --strict --no-interactive` passes; verify the output is clean
- [x] 3.2 Synthesise the fixture with no options and compare with 2.4.0; verify zero differences
- [x] 3.3 Corner case and security reports committed; verify both record PASS

## 4. Release

- [ ] 4.1 Minor release by the workflow; verify the version appears on PyPI
  - Not done on purpose: releases are serialised by the owner across three parallel sessions, so this pull request does not bump the version and does not release.
- [ ] 4.2 Fill the Log; merge and archive; verify `openspec validate --all --strict` passes
