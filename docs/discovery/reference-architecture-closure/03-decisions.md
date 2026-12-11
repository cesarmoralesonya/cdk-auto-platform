# Gate B: architecture decisions

Level: module of the platform `cdk-auto-platform` (library) plus changes in `iden-q-tx-platform`. Archetype: shared
library and infrastructure foundation. No new repository, no cloud resource. xtellaris stays read only.

| ID | Decision | Rejected alternative |
| --- | --- | --- |
| E1 | The envelope is a new typed declaration, `ServerlessWorkload`, evaluated by a pure function that returns figures and verdicts; the annotation is one rendering of it. `ServerlessAssumptions` and `report_serverless_limits` keep their signatures | Editing `ServerlessAssumptions`: published API, and the old output would silently change meaning |
| E2 | The identity cost line follows the declared mechanism (`cognito`, `custom-authorizer`, `custom-authorizer + usage-plan`), reusing `models/auth` | Always printing Cognito: the wrong number for iden-q |
| E3 | Over a limit the report raises at synth naming the limit, the declared value and what to do; between 80% and 100% it adds a warning. A raised quota is declared with a reason, never assumed | Print only: owner chose refusal (Q5) |
| E4 | The report is callable on any construct and the builder calls it too; tx-platform calls it from `app.py` before adopting the builder | Waiting for step 9 (Q4) |
| E5 | Product specific cost lines are a parameter (`fixed_monthly_lines`), never defaults | Kinesis, Config in the library: product names in a library |
| E6 | G1 and G2 are options whose defaults keep today's library output; each reproduces tx-platform's output with the option set. Hardening (TLS only policies, SQS managed encryption) is a separate flag tx-platform turns on in its own pull request | Allowlisting differences in tx-platform (rule of its program) |
| E7 | The narrower poller grant (`ChangeMessageVisibility` and `GetQueueUrl` dropped) is the **one** accepted difference, because nothing under `src/` calls them; it is a named allowlist entry, owner confirms at this gate | A library option to keep the wider grant: carries a permission nobody uses |
| E8 | Stale constants: warning kept, plus a refresh task dated 2027-05-25 in the library docs and in tx-platform's program | Raising when stale: stops a deploy for a document problem (earlier decision D2) |
| E9 | The proof of "no infra change" stays the `Infra Diff` of each pin bump pull request (Q8). The library tests that the report leaves the template identical | A downstream check in the library: needs credentials across repositories |
| E10 | Housekeeping closes the 13 library folders and states in the composition docs that the Cognito cell is proved by fixture only (Q10) | Reading xtellaris in tests: it is read only by decision |

## Risks
| Risk | Check |
| --- | --- |
| The envelope refuses a workload tx-platform already runs, breaking its synth | The first tx-platform call is a pull request with `Infra Diff` and a synth on both environments; the declared numbers are the ones confirmed at this gate |
| The 150 ms assumption hides a heavy endpoint | N11: heavy endpoints declare their own profile; the report prints which profile is assumed |
| The stale warning fires under `--strict` on 2027-06-08 | Refresh task dated before it (E8); tx-platform does not use `--strict` (grep of its workflows and `deploy.sh`) |
| An option for G2 changes default output of the library | Each option has a test that the default template equals 2.4.0 |
| The composition gate for steps 5 to 9 needs a dev deploy | Existing changes already list it; no new spec |

## What stays in existing changes (no new spec)
`adopt-split-key` (rerun the comparison with 2.4.0), `adopt-deterministic-references` 4.2 (a person with the account),
`adopt-lambda-observability` (after `add-lambda-observability-options`), `adopt-domain-events-package` (after
`add-domain-events-adoption-options`), `adopt-rest-api-and-lambda-authorizer`, `adopt-serverless-composition`.
