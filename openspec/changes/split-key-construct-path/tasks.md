## 1. Tests first

- [x] 1.1 Failing tests for the requirements, including the default pinned with path metadata on
- [x] 1.2 The reference fixture: HMAC_256 and ML_DSA_44 against a hand built `kms.Key`, `Metadata` included

- [x] 1.3 Failing tests for the combined grant requirement

## 2. Implementation

- [x] 2.1 `SplitKeyConstructPath` and the `construct_path` argument with its validation
- [x] 2.2 The collision validation at synth
- [x] 2.3 `grant_sign_and_verify`
- [x] 2.4 Docs in `docs/split-key.md`

## 3. Verify

- [x] 3.1 `openspec validate split-key-construct-path --strict --no-interactive` passes
- [x] 3.2 The whole suite on `aws-cdk-lib` 2.278.0 and 2.235.1
- [x] 3.3 Corner case and security reports under this folder

## 4. Release

- [ ] 4.1 Minor release by the workflow. Not done here: the owner serialises releases and the version is not bumped in this pull request.
- [ ] 4.2 Fill the Log; merge and archive. Not done here: it follows the release, and the pull request is not merged by this session.
