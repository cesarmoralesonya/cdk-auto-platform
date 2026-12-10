# Lambda build context: measurement against a real multi image repository

Status: measured on a shallow clone of a real multi image repository, read only.
Only counts and generic patterns are recorded here.

## Result

| Measure | Value |
| --- | --- |
| Files named `Dockerfile*` (outside `.git` and `node_modules`) | 53 |
| Produced exclusions | 52 |
| Copy the whole context (return no exclusions) | 0 |
| Raised an error | 1 (`FileNotFoundError`: a named source is absent from a clean checkout) |
| Exclusions per Dockerfile (min / median / max) | 38 / 48 / 101 |
| Top level entries in the repository root (the Docker context) | 28 |
| Named sources checked for the safety property (52 Dockerfiles) | 461 |
| Named sources wrongly excluded | 0 |

Reading the numbers:

- The repository root is the Docker context. Every Dockerfile lists a handful of
  paths, so the derived exclusions remove the rest of the tree from the asset
  hash. A change outside those paths no longer changes the hash of that image.
- No Dockerfile uses `COPY . .`, so the "whole context returns none" case did not
  occur in this repository.
- The safety property held: for each of the 52 Dockerfiles, every `COPY` and
  `ADD` source (and the Dockerfile itself) is neither excluded nor under an
  excluded path.
- The one error is the documented behavior for a source that does not exist under
  the root. In a real build the source may be produced before the image is built.
  The caller must then pass an explicit `exclude`, or produce the source first.

## Command that produced it

```bash
git clone --depth 1 <source> "$SRC"          # outside this working tree
python3 -I measure.py "$SRC" "$PWD/src"
```

`measure.py` is a throwaway script, not kept in this repository. For every file
matching `Dockerfile*` under the source it calls
`lambda_context_exclusions(dockerfile, root)` with `root` set to the repository
root, and tallies: exclusions returned, empty result, and error type. For the
safety check it takes the Dockerfile and every source returned by
`_context_sources` and `_resolve_source`, unescapes the returned patterns, and
counts any needed path that equals an exclusion or sits under one.

## What was not measured

- **Image count.** The change cites 27 images "in the product that found it".
  That figure is not a count of this repository, so 53 against 27 is not a
  discrepancy to resolve. The 53 Dockerfiles split by path pattern into 17
  query handlers, 15 command handlers, 2 sweep handlers, 16 event consumers,
  2 platform handlers and 1 CI runner image. The CI runner image has a non Lambda
  base, so the repository holds 52 Lambda images. Each sits in its own directory
  and none is a variant of another (no two share content). Where the 27 came
  from, and whether it was an earlier size of this repository, could not be
  checked: the clone is shallow, so there is no history to compare.
- **Hash and deploy effect.** No asset hash was computed with and without the
  exclusions, and no deploy time was measured.
- **Build success.** No image was built, so "every named source stays included" is
  checked against the function's own source list, not against a real `docker
  build`. The check reuses the module's parsing, so it does not catch a parsing
  bug shared by both sides.
- **The one failing Dockerfile.** Not resolved; its missing source was not
  traced to a build step.
- **Other sources of hash change.** Files a Dockerfile fetches at build time (for
  example by URL) are outside the context and were not considered.
