## 1. Implementation

- [x] 1.1 `tests/` with pytest configuration and `requirements-dev` entries
- [x] 1.2 Template helper and one smoke test per package family (ecs, databases, monitoring)
- [x] 1.3 `build.yml`: run pytest on 3.12 and `openspec validate`

## 2. Verify

- [ ] 2.1 A deliberately broken assertion fails the build, then is removed
- [ ] 2.2 `openspec validate bootstrap-library-sdlc` passes

## 3. Close

- [ ] 3.1 Fill the Log in `design.md`
- [ ] 3.2 Merge, then archive this change
