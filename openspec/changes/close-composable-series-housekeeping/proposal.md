## Why

Thirteen change folders are open although their code is merged and released (2.0.0 to 2.4.0): the release and archive
boxes are unticked and some "read both products and record in the Log" tasks have no Log. A plan that is not ticked
lies for as long as it is open, and the composition document does not say which interchangeability cell is proved only
by fixture.

Provenance: G7, Q9, Q10 of `docs/discovery/reference-architecture-closure`.

## What Changes

- For each open folder: record the release evidence (version commit), fill the Log, tick or explain every box, archive.
- State in `docs/serverless-composition.md` that the synchronous plus Cognito cell is proved by fixture only, because xtellaris is read only.
- `openspec validate --all --strict` passes.

## Capabilities

### New Capabilities
- `series-closure`: every merged change of the series is closed with evidence, and the documents say what is not proved

### Modified Capabilities
None.

## Out of scope

- Any code change.
- Releasing anything.
- The new changes of this series (they close in their own pull requests).

## Consumer risk

None: documentation and archive moves only.

## Depends on

`report-serverless-envelope`, `add-lambda-observability-options`, `add-domain-events-adoption-options` merged or recorded.

Ready: yes
