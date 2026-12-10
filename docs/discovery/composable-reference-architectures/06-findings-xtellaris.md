# Findings in xtellaris (read only)

Source: reading of `xtellaris-platform` on 2026-12-10, checkout at its `main` (commit `2dc9dd4`). By decision of the
owner (Q10, Q12) nothing in that repository is changed. Each finding becomes a requirement of a library change, which
is where it is fixed for every consumer; nothing here is a request to edit xtellaris.

| ID | Finding | Evidence | Where it is captured |
| --- | --- | --- | --- |
| X1 | The API deploys with **no authorizer and every endpoint public** when `user_pool_id` is absent from the CDK context; a warning is printed and synth succeeds | `hybrid_platform_stack/api_gateway/infrastructure.py:154-173` | Requirements A2 and A3 in `model-serverless-auth` and `add-cognito-authorizer` |
| X2 | The warning is a `print`, not a CDK annotation, so it is invisible to tooling | same lines | iden-q already moved prints to annotations (its task 3.8); the library uses annotations |
| X3 | Throttling is one stage wide bucket (1,000 per second, burst 2,000); no per caller plan, so one noisy client takes the whole stage | same file, stage options | `add-usage-plans`, which exists for exactly this gap |
| X4 | `cdk-auto-platform` is **not pinned** in `requirements.in`, so any published version changes its synth | `requirements.in` | The library cannot fix it. It is noted for the owner of xtellaris: iden-q pinned exactly in its change `adopt-table-components` |
| X5 | The same shape as iden-q's gateway enrolment (a command and a query per feature, public lists) was written a second time | `enroll_commands`, `enroll_queries` | `add-rest-api-package` takes the lists as parameters |
| X6 | Gateway error responses carry CORS headers (a comment explains that authorizer 401 and throttle 429 would otherwise appear as network errors) | `_configure_gateway_responses` | Kept as a requirement in `add-rest-api-package` |

Not compared: the 396 line `core_services` of xtellaris against the iden-q one, line by line. The map assumes the same
shape (a function per command and query with environment and grants), which `add-cqrs-functions-package` verifies in its
first task before extracting.
