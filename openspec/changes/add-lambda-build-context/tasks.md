## 1. Tests first

- [x] 1.1 Failing tests for the three requirements, with a hash comparison fixture
- [x] 1.2 A guard test that the package carries no product string

## 2. Implementation

- [x] 2.1 The Dockerfile reader (multi stage, `--from`, wildcards)
- [x] 2.2 Path escape refusal
- [x] 2.3 Docs with the monorepo explanation

## 3. Verify

- [x] 3.1 `openspec validate add-lambda-build-context` passes
- [ ] 3.2 Run it against a real multi image repository's Dockerfiles and report the exclusions it derived (not verified: the repository could not be attached, see `docs/measurements/lambda-build-context.md`)

## 4. Release

- [ ] 4.1 Minor release by the workflow
- [ ] 4.2 Fill the Log; merge and archive
