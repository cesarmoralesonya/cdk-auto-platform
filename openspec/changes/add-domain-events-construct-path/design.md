## Context

Evidence: the measurement of library 2.5.0 `DomainEvents` against the real `MessagingStack` in tx-platform step 6,
reported by the parent session on 2026-12-11 (not re-measured here, and the 84 individual paths were not supplied), the
2.5.0 source (`packages/domain_events/domain_events.py`, `models/events/consumer_spec.py`) and the pattern of
`split-key-construct-path` (`packages/split_key/split_key.py`). This change is a draft: no code is built until the owner
approves it.

Figures used, each with its unit, source and read date:

| Figure | Value | Source | Read |
| --- | --- | --- | --- |
| Resources compared | 159 library against 159 product | tx-platform step 6 measurement, via parent session | 2026-12-11 |
| Path metadata differences per environment | 84 = 32 queues + 16 queue policies + 16 subscriptions + 4 topics + 16 event source mappings | same | 2026-12-11 |
| Of those, explained by nesting under `<id>` | 68 (every row except the 16 mappings) | derived: the mapping is created under the function, see decision 4 | 2026-12-11 |
| Role policies with a narrower poller grant | 16 per stack | same | 2026-12-11 |
| Actions in the library poller grant, in the product grant | 3 actions, 5 actions | `_CONSUME_ACTIONS` in `domain_events.py`; the parent session's measurement of `Statement[1].Action` | 2026-12-11 |
| Allowlist entries if the narrower grant is accepted | 16 per stack | the infra diff matches the exact pair (stack, logical id), per the parent session | 2026-12-11 |
| CDK versions to compare | aws-cdk-lib 2.235.1 and 2.278.0 | `split-key-construct-path` task 3.2 | 2026-12-11 |

Not verified in this session: that `ChangeMessageVisibility` and `GetQueueUrl` are not needed by the Lambda poller. The
AWS page for Lambda with SQS was fetched but its text lists no permission names, so the claim rests on E7 (a grep of
`src/` of the first adopter, which only proves the product code does not call them, not what the poller does) and on the
comment in `domain_events.py` that cites the `AWSLambdaSQSQueueExecutionRole` set. Task 4.4 reads the AWS managed policy
before release.

## Consistency with earlier decisions

- E6: options whose defaults keep today's output, each reproducing the product's output when set; hardening is a separate
  flag. Decisions 1 to 4 follow it. Option A of decision 5 has the same shape as `tls_only_policies` and
  `sqs_managed_encryption`: a named migration aid that the product removes in its own hardening pull request.
- E7 is reopened on purpose, once, in decision 5: it said the narrower grant is "the one accepted difference" as "a named
  allowlist entry". The measurement shows 16 entries per stack. The owner chooses again; nothing else of E7 is touched.
- E5 (no product names in the library) holds: the layout rule is structural and names no product resource.
- E8 to E10 are untouched; the proof of "no infra change" stays the `Infra Diff` of the pin bump.
- `add-domain-events-adoption-options` decisions kept: defaults equal the published output, flags named for what they
  change, a security weakening visible in the diff.

## Decisions

### 1. `construct_path`: the `SplitKey` design, mirrored
A `DomainEventsConstructPath` enum, `NESTED` (default) and `HAND_BUILT`, also accepted as the strings `"nested"` and
`"hand_built"`. An unknown value, `None` or a non string raises `ValueError` naming the argument and both values.
Rejected: a boolean (cannot name the layout, cannot grow), a free text path (lets a caller write any string into the
metadata and defeats the diff the option exists to make honest), placing the resources directly in the caller's scope
(a second construct with the id of the `DomainEvents` throws, and every logical id would change, a breaking change for
every consumer), a normaliser in the consumer's gate (an empty allowlist is a deliberate control, and a rule that drops
`aws:cdk:path` hides every future path difference).

### 2. What `hand_built` rewrites, and how
It drops the `<id>` segment of the `DomainEvents` from `Metadata.aws:cdk:path` of every `CfnResource` under it: the
topic and its policy, each queue and dead letter queue and their policies, each subscription, each dead letter alarm. It
changes nothing else, so logical ids, properties, grants and `DependsOn` are as in 2.5.0 and the id pins keep their
meaning. It only rewrites a path CDK already wrote, so with path metadata off the template has no `Metadata` with or
without the option.
The rewrite is an `Aspect` on the construct, not a pass in `__init__` as in `SplitKey`. Reason: `SplitKey` owns a closed
tree (one key, one alias), but the tree of `DomainEvents` is open: `add_to_resource_policy` creates the queue `Policy`
child when first called, and a consumer of the package can add children later. An aspect reaches every `CfnResource` at
synth whatever order it was built in. Rejected: a one time pass in `__init__`, which would miss a resource created after
construction and leave a silent path difference.

### 3. What it refuses (fail closed)
(1) An unknown `construct_path` raises at construction. (2) With `hand_built`, a validation fails synth when a construct
outside the `DomainEvents` already owns one of the reported paths (a sibling named `Topic`, or `<name>Queue`), naming
the path and the two ways out (rename the sibling or use `nested`). (3) With `hand_built`, a second `hand_built`
`DomainEvents` in the same scope fails synth naming both ids: both would report `<scope>/Topic/Resource`, and a diff
cannot tell them apart; a sibling scan alone misses this because the paths do not exist as constructs. It does not
refuse a combination with id pins or any other option: the option cannot change a logical id, so no combination is
unsafe. Rejected: a warning (nothing reads a warning at synth).

### 4. The event source mapping: nesting does not explain it
`connect` creates the mapping with `function.add_event_source_mapping(f"{name}Mapping")`, so it lives under the
function, outside `DomainEvents`. Dropping the `<id>` level cannot change its path. Its 16 differences must come from the
construct id (the product probably adds the source through `SqsEventSource`, whose id is `SqsEventSource:` plus the
unique id of the queue) or from the function scope. Decision: add `ConsumerSpec.mapping_construct_id`, default
`{name}Mapping`, so the product passes the literal id it has. It is the same mechanism as the existing `ids`: the
adopter states what is deployed. Rejected: computing `SqsEventSource:<unique id>` inside the library (the unique id
depends on the queue's real path, which `hand_built` does not change, so the result would still differ, and it would
copy a CDK internal); using `SqsEventSource` in `connect` (changes the mapping id, hence the path, of every existing
consumer).
Condition: this is built from the 16 pairs of the measurement. If the pairs show another cause (a different function
scope, a different suffix), this decision and its requirement are replaced before the owner approves. Task 1.2 records
the 16 pairs and the 68 nesting paths first.

### 5. The poller grant: owner decision, two options
| | A. `poller_grant="cdk_consume_messages"` (library option, default `narrow`) | B. Accept the narrower grant, 16 allowlist entries per stack with a reason |
| --- | --- | --- |
| Template diff of the adoption | Zero: the statement is rendered by `queue.grant_consume_messages` itself, so actions and order equal the product's | 16 differences per stack, each an allowlist entry for (stack, logical id) |
| Least privilege, deployed state | Unchanged from today: the product keeps the 5 actions it has; two (`ChangeMessageVisibility`, `GetQueueUrl`) are not known to be needed, both scoped to the consumer's own queue ARN | Better: the role loses two actions on 16 queues per stack at adoption |
| Least privilege, default for new consumers | Unchanged: `narrow` stays the default | Same |
| Maintenance | A named flag the product removes in its hardening pull request (same pattern as the two E6 flags); the library keeps it forever because removing a published option is breaking | The allowlist grows by one entry per consumer per stack forever, and E6 already rejected "allowlisting differences in tx-platform" |
| Zero diff program rule | Kept | Broken 16 times per stack |
| Cost of being wrong about the two actions | None: nothing is removed | A consumer that needs them breaks at runtime; the adopter learns it in production |
| Reopens | E7 | Nothing, but E7's premise (one entry) is false |

Which preserves least privilege and zero diff best: B preserves least privilege best at adoption and A preserves zero
diff exactly; neither does both in one step. A followed by the product's own hardening step (setting `narrow` again, which
is a visible 16 line diff in one reviewed pull request) reaches both, without ever putting an allowlist entry in place.
Recommendation: A, as a time boxed migration aid, for the same reason E6 gave for TLS and encryption: the program rule is a
zero diff, and the narrowing is a decision of its own that deserves its own diff. If the owner prefers B, this
requirement and the option are removed, and `docs/domain-events.md` only records the 16 entries and the reason.
Implementation of A: call `queue.grant_consume_messages(function)` rather than listing five strings, so the order and
content follow CDK exactly and a CDK change shows up as a failing equality test, not as a silent drift. With a key, that
call also grants decrypt, and the library already calls `grant_decrypt`; task 2.5 proves the policy has no duplicate
statement. Rejected: a free list of actions (arbitrary permissions through a parameter), and making `cdk_consume_messages`
the default (a wider grant for every consumer).

### 6. One minor release with the observability change
`add-lambda-observability-output-parity` and this change both add optional parameters with unchanged defaults, so both
ship in one minor release, 2.6.0, by the release workflow after the owner approves the builds; releases stay serialised
by the owner. If only one change is approved, 2.6.0 ships with that one. Step 6 of tx-platform stays unticked until a
release containing this change is pinned there.

## Edge cases the measurement may have missed

| # | Edge case | Handling |
| --- | --- | --- |
| 1 | The 16 mappings are not a nesting effect | Decision 4 |
| 2 | A sibling construct named `Topic` or `<name>Queue` in the caller's scope | Refused at synth (decision 3) |
| 3 | Two `DomainEvents` in one scope with `hand_built` | Refused at synth (decision 3); two with the default stay fine |
| 4 | Resources created after construction (queue `Policy` child, user added children) | The aspect rewrites at synth (decision 2); a test adds one after construction |
| 5 | Dead letter alarms (`<name>DeadLetterDepthAlarm`) and the topic policy of `tls_only_policies` | In the rewrite set and in the requirement; the 84 do not include them because the product has neither, so they are covered by the unit fixture only |
| 6 | `construct_id` `Default` for the `DomainEvents` | The metadata path still holds the segment `Default`; the rewrite removes whatever id the instance has. A test covers the id `Default` |
| 7 | Path metadata disabled | No `Metadata` added (requirement) |
| 8 | Key policy statements for SNS, the queue `DependsOn`, grants to the publisher | Not resources with a path; untouched |
| 9 | aws-cdk-lib 2.235.1 against 2.278.0: the aspect and the metadata key could differ | The suite and the fixture run on both (task 4.2) |
| 10 | `poller_grant` with a KMS key: duplicate decrypt statement | Task 2.5 and a scenario |
| 11 | The allowlist of the consumer is keyed by logical id, which the option leaves unchanged | No change to existing allowlist entries |
| 12 | Two actions not needed by the poller, only inferred | Task 4.4 reads the managed policy; until then it is flagged as unverified |

## Threat model

Assets: message integrity, who may read a queue. Abuse and failure: option A widens the poller grant by two actions on
the consumer's own queue (opt in, named, equal to what is deployed, default narrow; an auditor can search for the value
`cdk_consume_messages`); a `hand_built` path hiding a real difference (it rewrites only the one segment, so a test
compares every resource after removing `Metadata`); a path collision making a diff ambiguous (refused). No new
permission appears at the default.

## Operations

Rollback: stop passing the options; default output equals 2.5.0. Post check: synth of the fixture with no option equals the
snapshot; the adopter's `Infra Diff` shows no replacement and, with A, no policy change. The IAM simulation commands of
`docs/domain-events.md` apply to both values and are rerun for `cdk_consume_messages`.

## Migration plan

Land, release 2.6.0, then tx-platform raises its pin in its own pull request, passes `construct_path="hand_built"`, the
mapping construct ids and (option A) `poller_grant="cdk_consume_messages"`, and compares the `Infra Diff`. A later pull
request of its own removes the flag and accepts the visible 16 line narrowing.

## Risks and trade-offs

Each option widens the surface the library keeps. Three small ones are added. The riskiest is the premise of decision 4,
which rests on a diagnosis, not on the 16 pairs; the design is explicit that it is replaced if the pairs disagree.

## Open questions for the owner

1. Poller grant: A (`poller_grant="cdk_consume_messages"`, recommended, zero diff, reopens E7) or B (16 allowlist entries per stack, narrower grant).
2. Mirror `SplitKey` exactly with an aspect that rewrites the path of every resource, including later ones (recommended).
3. Accept that the 16 mappings need `ConsumerSpec.mapping_construct_id` and that the design is replaced if the 16 pairs show another cause.
4. Ship both changes in one release, 2.6.0 (recommended).
5. Refuse two `hand_built` `DomainEvents` in the same scope (recommended) or allow it.

## Log

Draft. Entries are added while the build runs; each task writes what it taught that this design did not say.

- 2026-12-11, drafting: reading `connect` showed the mapping is created under the function, so 16 of the 84 differences
  cannot come from nesting (decision 4). Reading `_subscribe` showed the queue `Policy` child is created lazily by
  `add_to_resource_policy`, which is why the rewrite is an aspect (decision 2). The AWS Lambda with SQS page did not list
  permission names in the fetched text, so the claim about the two actions is not verified here.
