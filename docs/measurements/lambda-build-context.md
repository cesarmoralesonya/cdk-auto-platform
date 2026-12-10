# Lambda build context: measurement against a real multi image repository

Status: **not verified**. Task 3.2 of the `add-lambda-build-context` change is
still open.

## What was meant to be measured

Run `lambda_context_exclusions` against every Dockerfile of a real multi image
repository (the change mentions 27 Lambda images) and record:

- how many Dockerfiles the repository has;
- how many of them produced exclusions;
- which Dockerfiles copy the whole context and so return none;
- whether every source a Dockerfile names stays included (the safety property of
  the spec).

## Why there is no result

The session that ran this task could not attach the source repository. The
`add_repo` call (read access) was denied by the session's permission classifier,
so the repository was never cloned and no Dockerfile was read. No workaround was
attempted, because the denial is a decision about access that this task does not
get to bypass.

Nothing in this file is an estimate. There are no counts because nothing was
run.

## Command to produce the result

Run from a checkout of this repository, with the multi image repository cloned
read only outside this working tree at `$SRC`:

```bash
python -I - "$SRC" <<'PY'
import sys
from pathlib import Path
from cdk_auto_platform.modules.custom_lambda.build_context import (
    lambda_context_exclusions,
)

root = Path(sys.argv[1])
dockerfiles = sorted(p for p in root.rglob("Dockerfile*") if ".git" not in p.parts)
produced = whole = failed = 0
for dockerfile in dockerfiles:
    try:
        exclusions = lambda_context_exclusions(dockerfile, root)
    except (ValueError, FileNotFoundError) as error:
        failed += 1
        print("error", type(error).__name__)
        continue
    if exclusions:
        produced += 1
    else:
        whole += 1
print(len(dockerfiles), produced, whole, failed)
PY
```

The output is only counts: Dockerfiles found, with exclusions, copying the whole
context, and raising an error. The safety property is checked by confirming, for
each Dockerfile, that every `COPY` and `ADD` source still matches no returned
pattern. Only counts and generic patterns belong in the report.

## What was not measured

Everything: Dockerfile count, exclusion count, whole context Dockerfiles, error
cases, the safety property, and the effect on asset hashes and deploy time.
