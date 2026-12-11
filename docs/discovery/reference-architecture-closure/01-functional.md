# Gate A: closing the composable reference architectures (status and remaining work)

Source: `00-transcript.md` (typed, not reviewed). Date: 2026-12-11. Follow-up of
`docs/discovery/composable-reference-architectures` (approved at both gates on 2026-12-10), which is the earlier
session whose specs survive. Nothing here re-opens its decisions (Q1 to Q12, D1 to D9, N1 to N6).

## Summary
The owner restates the goal of the earlier discovery and asks three things: review the surviving specs, say what is
left, and say which new specs are needed. The acceptance test is that deploying `iden-q-tx-platform` to dev after
adopting the library changes no infrastructure, or the minimum. The synth must show spend and load scope, because the
product cannot promise "zero to one million" unconditionally.

## What exists (verified in the checkouts on 2026-12-11)
| Fact | Evidence |
| --- | --- |
| All 11 changes of the series are built and merged in the library, now at 2.4.0 (rest api, cognito, lambda authorizer, usage plans, cqrs functions, domain events, static site, stack layout, composition, limits report, auth model) plus the five earlier ones | `src/cdk_auto_platform/packages`, `git log`, `__version__` |
| 13 change folders are still open in the library: code merged, but the `4.x` release and archive boxes are unticked, and some `1.x` "read both products and record in the Log" boxes are unticked (rest api 1.1, cqrs 1.1 and 1.2, domain events 1.1, stack layout 1.2, static site 1.1) | each `tasks.md` |
| tx-platform pins `cdk-auto-platform==2.4.0` and has adopted 3 of 9 steps (pin, Lambda context exclusions, `CqrsFunctions`); the zero diff gate `scripts/infra_diff.py` and an empty allowlist exist, but 4 allowlist entries for the invoke grant are present | `docs/COMPOSABLE_ADOPTION_PROGRAM.md`, `infra-diff-allowlist.yaml` |
| The limits report is called only by `ServerlessPlatformBuilder.build` (`platform_builder.py:79`). tx-platform does not use the builder (step 9, not started), so **its synth prints no limits today** | grep of both repos |
| Constants carry a read date of 2026-12-10 and warn after 180 days, so the warning starts on 2027-06-08 | `docs/serverless-limits.md`, `report.py` |

## Remaining work, by owner of the blocker
| ID | Item | Blocks | Needs |
| --- | --- | --- | --- |
| G1 | `adopt-lambda-observability`: `LambdaObservability` cannot choose alarm kinds, alarm names or keep today's ids, so the diff is not zero | step 5 | library change plus owner decision A or B |
| G2 | `adopt-domain-events-package`: the library adds TLS policies and SQS encryption, cannot build the consumerless `quantum` topic, `DisplayName` or the 5 s batching window, drops `ChangeMessageVisibility`, and has no `DependsOn` from subscription to queue policy | step 6 | library options plus owner answers 1 to 6 of its design |
| G3 | `adopt-split-key`: 2.4.0 has the options (deployed ids, optional rotation, no public key grant) but tx-platform has not run the comparison again | step 4 | a tx-platform measurement, no library work expected |
| G4 | Authorizer invoke grant: library has `grant_authorizer_invoke_account_scoped`; tx-platform changed only the 33 integration grants (allowlisted, 4 entries visible). Prod `get-policy` checks (4.2) need a person with the account | step 3 | a person with the account |
| G5 | `adopt-rest-api-and-lambda-authorizer`: empty identity source with TTL 0 never verified against CloudFormation; step also needs `adopt-cqrs-functions` 4.2 (IAM simulation of prod roles, needs the account) | step 8 | a dev deploy |
| G6 | `adopt-serverless-composition`: CloudFormation acceptance of the builder's empty base stacks never verified | step 9 | a dev deploy |
| G7 | Library bookkeeping: 13 open folders, release and archive boxes, missing "what is generic" Logs | the library's own `validate --all` and any audit | no owner input |
| G8 | **The synth does not show the load and spend scope for the products that matter** (G-limits below) | the owner's central requirement | new work |

## Gaps in the earlier series (what the owner's request exposes)
| ID | Finding | Why it matters |
| --- | --- | --- |
| L1 | The report is welded to the builder. A product that adopts components one at a time, as tx-platform does by design (zero diff, nine steps), never gets it | The promise "the synth shows it" is false for the only product that is adopting |
| L2 | The report prints a reference workload (1M users, 100 requests each) with the identity cost of Cognito. It does not say **which constraint binds first for the chosen mechanism** (Cognito cost, 10,000 API keys, 5,000 burst, 1,000 Lambda concurrency, 29 s timeout, authorizer cache) | "We cannot promise 0 to 1M" needs a stated envelope: users or requests below which the stack works as declared, the figure that binds, and what to do after it |
| L3 | The assumptions are the library's defaults, not the product's. iden-q has no Cognito (custom authorizer, cache 0), so a Cognito cost line is the wrong line for it | A wrong number in an auditor-facing synth line is worse than none |
| L4 | The stale warning is a time bomb: from 2027-06-08 it appears in every consumer synth. If any consumer runs `--strict` it turns red with no code change | Needs a decision before it fires. tx-platform's workflows and `deploy.sh` do not use `--strict` (grep); xtellaris and other consumers not checked |
| L5 | The "no infra change" proof covers only changes in a pull request. Nothing proves that the **library release itself** (a bump of the pin) leaves tx-platform's template unchanged, other than the manual `Infra Diff` of that pin PR | The test the owner names is exactly this; it exists per pull request, not as a standing check on the library side |
| L6 | The interchangeability matrix (six cells) is claimed complete after `add-serverless-composition`, but only two cells exist as real products, and the zero diff is proven against only one of them (iden-q) | xtellaris is read only by decision (Q10, Q12), so its cell is untested against a real stack |

## Assumptions
1. The previous decisions stand, including xtellaris read only and ECS out of the series.
2. "El minimo posible" means: zero template differences except entries in `infra-diff-allowlist.yaml` that the owner
   accepted on purpose (today: the account scoped invoke grant, owner decision).
3. The info annotation of the limits report changes no template (the library has a test), so adding it is zero diff.
4. No new repository and no cloud resource are needed; the dev deploy is done by the `deploy-dev` label, by the owner's workflow.

## Open questions
| ID | Question | Readings | Recommended default |
| --- | --- | --- | --- |
| Q1 | Is the goal now to **finish** the tx-platform adoption (steps 3 to 9) or to **generalise** further (new artifacts from tx-platform and xtellaris)? | (a) finish only; (b) finish plus new extractions; (c) new extractions first | **a**: every open step already has a named blocker, and a new extraction multiplies the diff risk |
| Q2 | Library gaps G1 and G2 change the library's output. Do you accept them as **opt-in options** so tx-platform keeps its exact output (alarm kinds, names, consumerless topic, display name, batching window), with hardening (TLS policy, SSE) as a separate opt-in that tx-platform enables in its own PR? | (a) opt-in options, zero diff first, hardening later; (b) accept the hardening as a diff in tx-platform now | **a** (it is the rule `adopt-domain-events-package` already records) |
| Q3 | Observability, path A (library reproduces today's alarm names and ids) or B (accept renamed alarms and a duration alarm in prod)? | A / B | **A** |
| Q4 | Where must the limits report appear in tx-platform's synth? | (a) a standalone call from `app.py`, before step 9 (zero template diff); (b) only after the builder is adopted | **a** |
| Q5 | What does "alcance" mean to you: a printed envelope per mechanism (users, requests per second, monthly cost, binding limit), or also a hard refusal at synth when the declared workload exceeds a limit (for example more than 10,000 API keys)? | (a) print only; (b) print plus a refusal on declared workloads over a hard limit; (c) b plus a warning near 80% | **c** (fail closed, per both CLAUDE.md files) |
| Q6 | What numbers should iden-q declare as its own workload (users, requests per user, peak, authorizer cache TTL, command profile)? The defaults N1 to N4 are assumptions of the library, not iden-q's | the owner gives numbers; or we read `docs/PLATFORM_COSTS.md`, `DEV_COST_PROGRAM.md` and the stress tests | **read the repository numbers first and confirm** |
| Q7 | The stale warning on 2027-06-08: warn only, or add a documented refresh task the owner owns (a dated reminder in the program)? | warn only; warn plus a task | **warn plus a task** |
| Q8 | Is a standing check wanted that fails the library's CI when a release changes tx-platform's template (a "downstream diff"), or is the per pull request `Infra Diff` of the pin bump enough? | (a) enough; (b) a downstream check in the library | **a**, because the pin bump PR already does it and a cross repository check needs credentials we do not have |
| Q9 | Do the 13 open library folders get closed in one housekeeping change (tick, Log, archive), or is that out of scope here? | one change; out of scope | **one change**, no TODO left behind |
| Q10 | The third reference cell (synchronous with Cognito) is tested only by fixture because xtellaris is read only. Accept that, and state it in the docs? | accept and state; or a read only synth of xtellaris in the library tests | **accept and state** |

## Terms heard
| Heard as | Probably | Confirmed |
| --- | --- | --- |
| tx-platform | `iden-q-tx-platform` | no |
| auto-platform | `cdk-auto-platform` | no |
| arquitectura de referencia serverless soa sincrono y por eventos | the two CQRS styles of the earlier discovery | no |
| alcance de gasto y carga | the cost and load envelope printed by the limits report | no |
| de 0 a 1 millon | zero to about one million monthly active users | no |

## Stop
Gate A. Nothing was committed, no repository or cloud resource was created, and no audio was involved.

## Owner answers (Gate A, 2026-12-11)
| Q | Answer | Reading used from here on |
| --- | --- | --- |
| Q1 | terminar | Finish the tx-platform adoption (steps 3 to 9). No new extraction in this series |
| Q2 | si | G1 and G2 become opt-in library options that reproduce today's output; hardening is a separate opt-in tx-platform enables in its own PR |
| Q3 | a | Observability path A: the library reproduces today's alarm kinds, names and ids |
| Q4 | si | The limits report is called from tx-platform's `app.py` before step 9 |
| Q5 | rechazar y avisar | Print, warn at 80% of a limit, refuse at synth above it |
| Q6 | leer y confirmar | The iden-q workload is read from the repository (`02-nonfunctional.md`) and confirmed at Gate B |
| Q7 | avisar y fijar tarea | Stale warning plus a dated refresh task with an owner |
| Q8 | basta el pr (written "pr dump") | The `Infra Diff` of the pin bump pull request is the proof; no downstream check in the library. "pr dump" is read as "the PR is enough" |
| Q9 | si | One housekeeping change closes the 13 open folders |
| Q10 | aceptar | The Cognito cell is proved by fixture only; the docs say so |
