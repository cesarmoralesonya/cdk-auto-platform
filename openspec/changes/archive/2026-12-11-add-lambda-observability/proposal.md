## Why

The library monitors ECS services; a function erroring or being throttled is visible only to someone already looking at its log group. The product that found this had tracing on (LambdaPug defaults it) and no alarm or dashboard at all. Pattern P4.

## What Changes

- `LambdaObservability` takes the list of functions and creates, per function, alarms on errors, throttles and duration near the timeout, and one dashboard.
- An optional alarm action (an SNS topic) is wired when given.
- Thresholds are explicit parameters with documented defaults; the cost is documented next to them.
- Tracing is not touched: `LambdaPug` already defaults it to ACTIVE.

## Out of scope

- Paging and on call routing: the consumer owns the topic.
- Log based metrics and anomaly alarms.
- Migrating iden-q or xtellaris to the construct: each product adopts it in its own change after the release.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.

## Consumer risk

Additive and opt in. The risk is cost: three alarms per function are flat monthly charges (see `02-nonfunctional.md` in the discovery: about $7.10 per month for 27 functions beyond the free tier). Contained by documenting it and by alarms being created only when the consumer instantiates the construct.
