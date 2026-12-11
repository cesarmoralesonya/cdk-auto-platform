## Context

The open folders are listed in `01-functional.md` (G7). Release evidence is the `Version updated from X to Y` commit
that contains the change's merge; PyPI listing is verified by a person, because this environment cannot reach it.

## Decisions

### 1. Evidence, not assertion
A release box is ticked only with the version commit named in the Log. Rejected: ticking from memory.

### 2. A box that cannot be verified here stays open with a reason
PyPI presence and the README roadmap are checked by the owner. Rejected: ticking them unverified.

### 3. One pull request, one folder per commit
Rejected: one commit for all, which hides which folder taught what.

## Threat model

Assets: the accuracy of the record for an auditor. Abuse: a ticked box with no evidence (the guard of the earlier
change reads ticks against the diff).

## Operations

Rollback: revert the archive moves. Post check: `openspec validate --all --strict`.

## Migration plan

Tick, Log, archive per folder, then validate.

## Risks and trade-offs

Some tasks of the older folders cannot be verified retroactively (no corner case or security report exists); the Log says so instead of inventing one.

## Open questions

None.

## Log
