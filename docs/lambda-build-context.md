# Lambda build context

A Lambda image built with the repository root as its Docker context hashes every file in the repository. In a monorepo
with many images, editing one file changes the hash of all of them and every deploy rebuilds every image.

`lambda_context_exclusions` reads one Dockerfile and returns the patterns that keep every path it does not name out of the
asset hash. Pass them to `LambdaParams.exclude`:

```python
from cdk_auto_platform.modules.custom_lambda.build_context import lambda_context_exclusions
from cdk_auto_platform.modules.custom_lambda.infrastructure import LambdaParams, LambdaPlatform

params = LambdaParams(
    "orders",
    LambdaPlatform.DOCKER,
    relative_path="functions/orders",
    exclude=lambda_context_exclusions("functions/orders/Dockerfile", "."),
)
```

`dockerfile` is resolved against `root` when it is relative, and `root` is the Docker context. The Dockerfile itself always
stays in the context.

## What is read

- `COPY` and `ADD` sources, including the JSON array form, line continuations and wildcards (expanded against `root`).
- Comments and heredoc bodies are skipped.
- `COPY --from=<stage>` is another build stage, not the context, so it adds nothing to what the context needs. `ADD` of a
  URL is skipped for the same reason.

## What it refuses

| Case | Result |
|---|---|
| A source that resolves outside `root` (`COPY ../secrets /x`, or a symlink leaving the root) | `ValueError` naming the source |
| A Dockerfile outside `root` | `ValueError` |
| A source that does not exist | `FileNotFoundError` naming the source |
| A source with a variable (`COPY $SRC /x`) | `ValueError`: pass an explicit `exclude` |

## A whole context copy

`COPY . .` (or `COPY / .`) needs every file, so the result is an empty list. This is intended and does not raise: nothing
can be left out without breaking the build. If you want the saving, copy only what the image needs.

## Notes

- The exclusions are listed from the files present at synth, so they are derived again at every synth.
- Directories that contain no needed path are excluded as a whole, so a large `node_modules` is never walked.
- A wrong exclusion usually fails the image build loudly because the source is missing, but it can ship a silently different image when a `RUN` tolerates a missing path (`cp ... || true`, a glob that expands to nothing) or reads the context in a way this derivation does not see. `RUN --mount=type=bind` without `from=` is read and keeps the whole context; other readers (an `ENV` or `ARG` path, a build script that opens a file) are not. Review the Dockerfile of an image whose build tolerates missing files.
- The derived exclusions are written for the Docker ignore mode of `Code.from_asset_image`. A name without a slash matches at every depth in the glob mode of `Code.from_asset`, so do not pass them to a `CODE` platform function.
