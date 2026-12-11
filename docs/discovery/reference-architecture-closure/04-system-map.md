# Gate B: system map and changes in build order

| Order | Change | Repository | Depends on | Answers |
| --- | --- | --- | --- | --- |
| 1 | `report-serverless-envelope` | cdk-auto-platform | none | G8, L1, L2, L3, L4, Q4, Q5, Q7 |
| 2 | `add-lambda-observability-options` | cdk-auto-platform | none | G1, Q3 |
| 2 | `add-domain-events-adoption-options` | cdk-auto-platform | none | G2, Q2, E7 |
| 3 | `close-composable-series-housekeeping` | cdk-auto-platform | 1, 2 released or recorded | G7, Q9, Q10 |
| 4 | `adopt-serverless-envelope` (created in `iden-q-tx-platform` on a fresh branch after the library release; scenarios below) | iden-q-tx-platform | 1 released and pinned | Q4, Q6 |
| 5 | existing: `adopt-split-key`, `adopt-lambda-observability`, `adopt-domain-events-package`, `adopt-rest-api-and-lambda-authorizer`, `adopt-serverless-composition` | iden-q-tx-platform | their library changes | Q1 |

```mermaid
flowchart LR
  E[report-serverless-envelope] --> H[housekeeping]
  O[observability-options] --> H
  D[domain-events-options] --> H
  E --> A[tx: adopt-serverless-envelope]
  O --> T5[tx: adopt-lambda-observability]
  D --> T6[tx: adopt-domain-events-package]
  A --> T9[tx: adopt-serverless-composition]
```

## `adopt-serverless-envelope` (tx-platform, scenarios to write there)
- **WHEN** `app.py` synthesises dev and prod with the declared workload **THEN** the API stack carries the envelope annotation and `Infra Diff` reports 0 differences.
- **WHEN** a pull request raises the declared peak above the concurrency budget **THEN** synth refuses naming the limit.
- **WHEN** the library pin is bumped **THEN** the refresh task of 2027-05-25 is ticked or moved with a reason.
- Out of scope: the builder, step 9.

## Not in this series
New extractions from tx-platform or xtellaris (Q1), re-laying out ECS stacks, any edit in xtellaris, a downstream
library check (Q8), measuring the heavy endpoints (a tx-platform task recorded in N11, done before they are declared).
