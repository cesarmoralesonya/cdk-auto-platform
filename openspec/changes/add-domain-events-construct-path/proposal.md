## Why

`iden-q-tx-platform` step 6 (`adopt-domain-events-package`) measured library 2.5.0 `DomainEvents` against the real
`MessagingStack` and found 159 resources against 159, with every property equal when `tls_only_policies=False`,
`sqs_managed_encryption=False` and the other adoption options are set. Two groups of differences remain, and the
product's infra diff gate has an empty allowlist, so each needs a decision (E6 of Gate B: the library reproduces the
product's output; hardening is a separate step).

(a) 84 `Metadata.aws:cdk:path` differences per environment: 32 queues, 16 queue policies, 16 subscriptions, 4 topics and
16 event source mappings. The pairs measured on 2026-12-11 (see the design) show two causes, not one:

- 68 resources (every row except the mappings) differ by the `<id>` level that `DomainEvents` adds **and** by the child
  construct ids the library chooses: `<name>Queue` against the product's `<name>-queue`, `<name>DeadLetterQueue` against
  `<name>-dlq`, `Topic` against `<domain>-topic`, and `Subscription` against the topic's unique id. Dropping the level
  alone would not make one of them equal.
- 16 mappings differ only by the child id under the function: `{name}Mapping` from `connect` against
  `SqsEventSource:<unique id of the queue>` from the CDK helper. The function parent is identical.

`DomainEvents` has no option for either; `SplitKey` got `SplitKeyConstructPath` in 2.5.0 for the one cause it had.

(b) The narrower SQS poller grant. The library grants the function `sqs:ReceiveMessage`, `sqs:DeleteMessage` and
`sqs:GetQueueAttributes` (3 actions); the product's role policies come from `queue.grant_consume_messages`, which adds
`sqs:ChangeMessageVisibility` and `sqs:GetQueueUrl` (5 actions). Decision E7 accepted this as "the one" difference and
a named allowlist entry. The infra diff allowlist matches the exact pair (stack, logical id), so the real cost is 16
entries per stack, one per consumer role policy, not one. That premise of E7 is false, so the owner is asked again.

## What Changes

- `DomainEvents(construct_path=...)`: `"nested"` (default, the 2.5.0 layout) or `"hand_built"` (or the
  `DomainEventsConstructPath` enum). `"hand_built"` rewrites `Metadata.aws:cdk:path` of every resource the construct
  owns so the `<id>` level is dropped, and only when CDK wrote the path. An unknown value raises at construction; a
  collision with another construct, or with a second `hand_built` `DomainEvents` that reports the same path, fails synth.
- Construct ids the adopter states, mirroring the existing logical id pins: `topic_construct_id` on `DomainEvents`, and
  `ConsumerSpec.construct_ids` (`queue`, `dead_letter_queue`, `subscription`, `event_source_mapping`). Defaults are the
  2.5.0 ids. A construct id changes the derived logical id, so setting one without the matching logical id pin raises
  and names the pin (fail closed).
- Decision (b), owner chooses (design decision 5): option A, `DomainEvents(poller_grant="narrow" | "cdk_consume_messages")`
  with the default `narrow` unchanged and the product's exact 5 action set as a migration aid (recommended); or option
  B, no library change and 16 explicit allowlist entries per stack, each with a reason.
- Version: one minor release, 2.6.0, shared with `add-lambda-observability-output-parity` (design decision 6).

## Capabilities

### New Capabilities
- `domain-events-construct-path`: the path layout, the stated construct ids and the poller grant choice of `DomainEvents`

### Modified Capabilities
None. `add-domain-events-adoption-options` is unarchived and owns `domain-events-options`; this change adds a separate capability so the two archive in any order.

## Out of scope

- The tx-platform adoption itself. Step 6 stays unticked until a release containing this change is pinned there.
- Any change to a logical id, a resource property or a grant default.
- Making `DomainEvents` extend a CDK construct, or placing its resources directly in the caller's scope (logical ids would change).
- A normaliser in the consumer's diff gate (the reason `split-key-construct-path` gave).
- Hardening (TLS only policies, SQS managed encryption): a separate flag the product turns on in its own pull request (E6).
- Building any code in this pull request: it holds the change artifacts only; the owner approves the design first.

## Consumer risk

Existing consumers: none. `construct_path` defaults to `"nested"` and `poller_grant` to `"narrow"`; a test pins the
default template, path metadata included, to the 2.5.0 output. `hand_built` changes `Metadata.aws:cdk:path` only, which
CloudFormation ignores, so it is no replacement and no update. Option A carries two permissions nobody calls, scoped to
each consumer's own queue ARN and equal to what is already deployed; it is opt in, named, and the default stays the
narrow set.

## Depends on

2.5.0. The unarchived `add-domain-events-adoption-options` is already in 2.5.0; archiving order does not matter.

Ready: built. Gate B approved on 2026-12-11 with every recommendation (see the Log of the design).
