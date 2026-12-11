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

### Closure record (2026-12-11)

Folder list checked against `openspec/changes/`: the request said 13 folders and named 14. All 14 were present and are
closed here (the extra one is `add-lambda-observability`). The four folders that are not released yet were not touched:
`report-serverless-envelope`, `add-lambda-observability-options`, `add-domain-events-adoption-options`, and the change
about SplitKey metadata paths (no folder with that purpose exists on main yet). The next housekeeping pull request closes
them once their versions exist. `__version__` on main is 2.4.0; releases 2.5.0 to 2.7.0 are pending.

Release evidence, derived with `git merge-base --is-ancestor` of each merge against each `Version updated from X to Y`
commit (the first version commit that contains the merge):

| Folder | Merge | First release (version commit) | Boxes left unticked |
| --- | --- | --- | --- |
| `add-cognito-authorizer` | PR 41 (`dada615`) | 2.2.0 (`208d4fb`) | 4.1 |
| `add-cqrs-functions-package` | PR 40 (`ae56b33`) | 2.1.0 (`d1d722c`) | 1.1, 1.2, 4.2, 5.1 |
| `add-domain-events-package` | PR 38 (`24ffbf1`) | 2.1.0 (`d1d722c`) | 1.1, 4.1 |
| `add-lambda-build-context` | PR 21 (`211b8fb`) | 2.0.0 (`ed94b6a`) | none |
| `add-lambda-observability` | PR 23 (`e6b5440`) | 2.0.0 (`ed94b6a`) | none |
| `add-rest-api-package` | PR 39 (`85c4602`) | 2.1.0 (`d1d722c`) | 1.1, 4.1 |
| `add-serverless-stack-layout` | PR 27 (`46ac2e8`) | 2.0.0 (`ed94b6a`) | 1.2, 3.2, 4.1 |
| `add-split-key-construct` | PR 18 (`b3856ca`) | 2.0.0 (`ed94b6a`) | none |
| `add-static-site-hosting` | PR 37 (`e9fc367`) | 2.1.0 (`d1d722c`) | 1.1, 4.1 |
| `collapse-rest-api-invoke-permissions` | PR 49 (`f05c513`) | 2.4.0 (`545413f`) | 4.1 |
| `model-serverless-auth` | PR 20 (`5eeac84`) | 2.0.0 (`ed94b6a`) | 4.1 |
| `report-serverless-limits-at-synth` | PR 22 (`53b44ac`) | 2.0.0 (`ed94b6a`) | 4.1 |
| `scope-github-oidc-trust` | PR 17 (`02b021a`) | 2.0.0 (`ed94b6a`) | 4.1 |
| `split-key-deployed-key-options` | PR 52 (`0d93bd2`) | 2.4.0 (`545413f`) | 3.2 |

What was ticked and what was not:

- Release boxes that name only the workflow (`add-lambda-build-context`, `add-lambda-observability`, `add-split-key-construct`,
  `split-key-deployed-key-options`) are ticked on the version commit. The first three shipped inside the 2.0.0 major bump,
  not as a minor release; each folder says so.
- Release boxes that ask for the PyPI listing and the README roadmap stay open in nine folders (`add-cognito-authorizer` 4.1,
  `add-cqrs-functions-package` 5.1, `add-domain-events-package` 4.1, `add-rest-api-package` 4.1,
  `add-serverless-stack-layout` 4.1, `add-static-site-hosting` 4.1, `model-serverless-auth` 4.1,
  `report-serverless-limits-at-synth` 4.1, `scope-github-oidc-trust` 4.1, whose box also says publish). This environment has no
  PyPI access and `README.md` has no roadmap section on main, so the owner checks both.
- Tasks never done are not ticked and not invented: the read both products tasks (`add-rest-api-package` 1.1,
  `add-cqrs-functions-package` 1.1 and 1.2, `add-domain-events-package` 1.1, `add-serverless-stack-layout` 1.2,
  `add-static-site-hosting` 1.1), the missing synth comparisons (`add-cqrs-functions-package` 4.2,
  `add-serverless-stack-layout` 3.2), the missing corner case and security reports (`collapse-rest-api-invoke-permissions`
  4.1), and the whole suite on the older CDK (`split-key-deployed-key-options` 3.2). Each says what is missing and who checks.
- Eight folders have no corner case or security report at all: the six without a `corner-cases` folder
  (`add-cognito-authorizer`, `add-cqrs-functions-package`, `add-domain-events-package`, `add-rest-api-package`,
  `add-serverless-stack-layout`, `add-static-site-hosting`) and the two later ones (`collapse-rest-api-invoke-permissions`,
  `split-key-deployed-key-options`). Their tasks do not require one, except `collapse-rest-api-invoke-permissions` 4.1.
- The archive followed the repository convention: `openspec archive` moved each folder to `archive/2026-12-11-<name>` and
  created the capability under `openspec/specs/`. Twelve new capabilities were created; the Purpose of each was written by
  hand because the command leaves a placeholder that `validate --strict` refuses. `rest-api` and `split-key` were
  archived in dependency order so the later delta applied to the earlier capability.
- Stale entry corrected: the Log of `add-lambda-build-context` said task 3.2 was pending; it was closed by PR 28.
- Q10: `docs/serverless-composition.md` now says the synchronous plus Cognito cell is proved by fixture only because
  xtellaris is read only.
