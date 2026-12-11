## Context

Evidence: the measurement of library 2.5.0 `DomainEvents` against the real `MessagingStack` in tx-platform step 6, with
the path pairs of dev (prod has the same shape and counts) relayed by the parent session on 2026-12-11 (not re-measured
here), the
2.5.0 source (`packages/domain_events/domain_events.py`, `models/events/consumer_spec.py`) and the pattern of
`split-key-construct-path` (`packages/split_key/split_key.py`). This change is a draft: no code is built until the owner
approves it.

Figures used, each with its unit, source and read date:

| Figure | Value | Source | Read |
| --- | --- | --- | --- |
| Resources compared | 159 library against 159 product | tx-platform step 6 measurement, via parent session | 2026-12-11 |
| Path metadata differences per environment | 84 = 32 queues + 16 queue policies + 16 subscriptions + 4 topics + 16 event source mappings | same | 2026-12-11 |
| Rows that differ by the `<id>` level and by the child construct id | 68 = 16 queues + 16 dead letter queues + 16 queue policies + 16 subscriptions + 4 topics | path pairs of the measurement, see the Log | 2026-12-11 |
| Rows that differ by the child id under the function only | 16 mappings (function parent identical) | same | 2026-12-11 |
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
outside the `DomainEvents` already owns one of the reported paths, naming the path and the two ways out (rename the
sibling or use `nested`). (3) With `hand_built`, two `DomainEvents` in the same scope that report the same path fail synth
naming both ids and the path: a sibling scan alone misses this because the paths do not exist as constructs. The measured
product has four instances in one stack (one per producer domain), so each must state a distinct `topic_construct_id`;
with distinct ids and consumer names no path is shared and synth succeeds. Rejected: a warning (nothing reads a warning
at synth).

### 4. Construct ids the adopter states (the measurement forced this; the first draft assumed nesting alone)
The pairs show that dropping the `<id>` level is not enough for any of the 68 rows: the product's child ids differ from
the library's (`<name>-queue` against `<name>Queue`, `<name>-dlq` against `<name>DeadLetterQueue`, `<domain>-topic`
against `Topic`, and for the subscription the topic's unique id against `Subscription`). The 16 mappings differ only by
the child id under the function (`SqsEventSource:<unique id of the queue>` against `<name>Mapping`); their function parent
is identical. Decision: the adopter states the construct id of each, as it already states the logical ids:
`topic_construct_id` on `DomainEvents` and `ConsumerSpec.construct_ids` (`queue`, `dead_letter_queue`, `subscription`,
`event_source_mapping`), each defaulting to the 2.5.0 id.
These are real tree ids, not a metadata rewrite, because the logical id of an unpinned resource and the child path
(`<queue>/Policy`) derive from them. Therefore a construct id changes the logical id unless that id is pinned, and the
construct refuses to build without the pin (queue needs `ids.queue`, `ids.queue_policy` and `ids.subscription` (a child of the queue); dead letter queue needs
`ids.dead_letter_queue` and, when its TLS policy exists, `ids.dead_letter_queue_policy`; subscription needs
`ids.subscription`; mapping needs `ids.event_source_mapping`; topic needs `topic_logical_id` and
`tls_only_policies=False`, because the topic policy has no pin). Fail closed: a missed pin would replace a queue and lose
its messages.
Rejected: computing `SqsEventSource:<unique id>` in the library (the unique id depends on the product's own queue path,
which the library cannot know, so only a literal stated by the adopter is correct); using `SqsEventSource` in `connect`
(changes the mapping id of every existing consumer); a metadata only rewrite of the child ids (the logical id and the
`Policy` child would still derive from the old ids, and the reported path would lie about the tree); a free text path per
resource (defeats the diff the option exists to make honest).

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
| 1 | The measurement first read as nesting only; the pairs show child id differences in all 84 rows | Decision 4 |
| 2 | A sibling construct named `Topic` or `<name>Queue` in the caller's scope | Refused at synth (decision 3) |
| 3 | Four `DomainEvents` in one scope with `hand_built` (the product shape) | Each states a distinct `topic_construct_id`; a shared reported path is refused at synth (decision 3); the default stays fine |
| 4 | Resources created after construction (queue `Policy` child, user added children) | The aspect rewrites at synth (decision 2); a test adds one after construction |
| 5 | Dead letter alarms (`<name>DeadLetterDepthAlarm`) and the topic policy of `tls_only_policies` | In the rewrite set and in the requirement; the 84 do not include them because the product has neither, so they are covered by the unit fixture only |
| 6 | `construct_id` `Default` for the `DomainEvents` | The metadata path still holds the segment `Default`; the rewrite removes whatever id the instance has. A test covers the id `Default` |
| 7 | Path metadata disabled | No `Metadata` added (requirement) |
| 8 | Key policy statements for SNS, the queue `DependsOn`, grants to the publisher | Not resources with a path; untouched |
| 9 | aws-cdk-lib 2.235.1 against 2.278.0: the aspect and the metadata key could differ | The suite and the fixture run on both (task 4.2) |
| 10 | `poller_grant` with a KMS key: duplicate decrypt statement | Task 2.5 and a scenario |
| 11 | The allowlist of the consumer is keyed by logical id, which the options leave unchanged (pins are required) | No change to existing allowlist entries |
| 13 | The mapping id embeds the unique id of the product's queue, an opaque 8 hex digit suffix the library cannot derive | Stated literally by the adopter; a typo shows as a path difference in the `Infra Diff`, not a resource change |
| 14 | A stated construct id with its pin missing | Refused at construction (decision 4) |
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

Each option widens the surface the library keeps. Three small ones are added. The riskiest is the number of construct ids
the adopter must state (five kinds per consumer, 16 consumers per stack); the pins rule keeps that safe, and the
adopter's pull request generates them from its existing id table.

## Open questions for the owner

1. Poller grant: A (`poller_grant="cdk_consume_messages"`, recommended, zero diff, reopens E7) or B (16 allowlist entries per stack, narrower grant).
2. Rewrite the `<id>` level with an aspect that reaches every resource, including later ones (recommended).
3. The measurement shows all 84 rows need stated construct ids, not only the 16 mappings: accept `topic_construct_id` and `ConsumerSpec.construct_ids`, each refused without its logical id pin (recommended).
4. Ship both changes in one release, 2.6.0 (recommended).
5. Refuse two `hand_built` `DomainEvents` in one scope that report the same path (recommended) or allow it.

## Log

Built. Entries are added while the build runs; each task writes what it taught that this design did not say.

- 2026-12-11, Gate B (task 5.1): the owner approved every recommendation. Q1: option A, `poller_grant` (E7 reopened). Q2:
  the `<id>` level is rewritten by an aspect. Q3: `topic_construct_id` and `ConsumerSpec.construct_ids` with the pin
  rules. Q4: one release, 2.6.0, with `add-lambda-observability-output-parity`. Q5: two `hand_built` instances that report
  one path are refused.

- 2026-12-11, build, what the plan did not say:
  - A stated queue construct id changes three logical ids, not two: the subscription is a child of the queue, so its
    logical id derives from the queue path. `construct_ids.queue` therefore needs `ids.queue`, `ids.queue_policy` and
    `ids.subscription` (decision 4 listed the first two). Found while building the product fixture: without the third
    pin the subscription logical id would have changed.
  - A mapping id already present on the function is refused by name; the tree would otherwise throw a generic error.
  - The collision validation compares the effective `Metadata` path of every resource in the scope (after the aspects
    ran, validation runs after aspects at synth), so a sibling `Topic` and a second `hand_built` instance are the same
    check. It is quiet when path metadata is off, because no path is reported then.
  - The product subscription id is the CDK unique id of the topic (`Messaging<topic id><8 hex>`), the mapping id is
    `SqsEventSource:<unique id of the queue>`; the fixture reads both from a stack written with the CDK helpers
    (`SqsSubscription`, `SqsEventSource`) and the library, given those literals, reports the same 84 paths and renders
    equal resources for the 68 nested rows and the 16 mappings. The library subscription already had the `DependsOn` on
    the queue policy that the CDK helper adds, so no difference remained there.
  - With `poller_grant="cdk_consume_messages"` the function role policy of a consumer equals the one of a hand built queue
    granted with `grant_consume_messages`, key case included; `connect` skips its own `grant_decrypt` in that mode.
  - Task 4.4: `AWSLambdaSQSQueueExecutionRole` v1 (edited June 14, 2018), read on 2026-12-11, lists exactly
    `sqs:ReceiveMessage`, `sqs:DeleteMessage` and `sqs:GetQueueAttributes` among the `sqs:` actions. The two extra actions
    appear in neither it nor the Lambda page, so the "not needed" claim now has a source.
  - Suite: the same three tests fail on aws-cdk-lib 2.235.1 before and after (`test_refusals.py`
    `test_an_authorizer_function_built_in_another_stack_is_refused_not_exported`, `test_cqrs_functions.py`
    `test_role_with_no_hook_holds_only_logs_and_read_on_the_declared_table`, `test_split_key.py`
    `test_every_allowed_spec_is_supported_by_the_pinned_cdk[ECC_NIST_EDWARDS25519]`); nothing fails on 2.278.0. The
    templates of the default fixtures and of the product fixture are byte equal on 2.235.1 and 2.278.0.
  - The independent corner case and security reports (task 3.4) were not produced: the reviewer agent types were not
    available in the build session.

- 2026-12-11, measurement received (dev; prod identical, paths relative to `<messaging stack>/<domain events stack>/`):
  the first draft of this change assumed nesting only, which the pairs disprove. One example per type, same pattern in
  every row of the group:

  | Type (count) | Product path | Library 2.5.0 path |
  | --- | --- | --- |
  | Queue (16) | `communications-auth-consumes-iam-queue/Resource` | `iam-events/communications-auth-consumes-iamQueue/Resource` |
  | Dead letter queue (16) | `communications-auth-consumes-iam-dlq/Resource` | `iam-events/communications-auth-consumes-iamDeadLetterQueue/Resource` |
  | Queue policy (16) | `communications-auth-consumes-iam-queue/Policy/Resource` | `iam-events/communications-auth-consumes-iamQueue/Policy/Resource` |
  | Subscription (16) | `communications-auth-consumes-iam-queue/<topic unique id>/Resource` | `iam-events/communications-auth-consumes-iamQueue/Subscription/Resource` |
  | Topic (4) | `estate-topic/Resource` | `estate-events/Topic/Resource` |
  | Mapping (16) | `<function id>/SqsEventSource:<queue unique id>/Resource` | `<function id>/communications-auth-consumes-iamMapping/Resource` |

  Logical ids are pinned and equal on both sides. The function parent of every mapping is identical. In the measurement
  the library instance of a producer domain `D` is created with construct id `{D}-events` and the consumer name is
  `{consumer domain}-{feature}-consumes-{D}`. The full lists stay in the tx-platform step 6 measurement; the fixture of
  task 1.2 reproduces the six rows above and one more consumer per producer domain.

- 2026-12-11, drafting: reading `connect` showed the mapping is created under the function, so 16 of the 84 differences
  cannot come from nesting (decision 4). Reading `_subscribe` showed the queue `Policy` child is created lazily by
  `add_to_resource_policy`, which is why the rewrite is an aspect (decision 2). The AWS Lambda with SQS page did not list
  permission names in the fetched text, so the claim about the two actions is not verified here.

- 2026-12-11, housekeeping after the release: library 2.6.0 is released (tag 2.6.0, PyPI lists 2.6.0), so task 5.2 is ticked. The change stays active: it is not archived while any task is open (see tasks.md for each reason).
