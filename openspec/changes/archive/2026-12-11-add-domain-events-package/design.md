## Context

The delivery is at least once, so consumers are idempotent; the package cannot enforce that and documents it. Numbers and limits come from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, read on 2026-12-10. The library follows its own
layers: declarations in `models`, single resource pugs in `modules` (a `PugModule` with a `Params` class), composed units in
`packages`, stacks in `stacks`.

## Decisions

### 1. Every queue has a dead letter queue and an explicit retry count

Rejected: An optional dead letter queue: a poison message would be retried until retention and hide a failure.

### 2. Filters on an event type attribute

Rejected: A topic per event: it multiplies topics and the permissions around them.

### 3. The topic and queues are one package

Rejected: Separate constructs for each: the event contract is a single concern and splitting it lets a consumer wire it half way.

## Threat model

Assets: the events and their integrity. Tampering and spoofing: who may publish is a grant the consumer makes through the hook of the functions package; the package grants nothing to publish by default. Information disclosure: unencrypted queues (refused). Denial: unbounded retries and recursion (bounded retry count; a consumer that republishes to its own topic is documented as an anti pattern).

Checklist sections that apply: events, secrets, cryptography, infrastructure, cost and denial of service.

## Operations

Observable: dead letter queue depth alarm. Rollback: revert the version and keep the ids. Post check: a message that fails the consumer `maxReceiveCount` times lands in the dead letter queue.

## Migration plan

1. Land the package with a fixture (one pull request).
2. Publish a minor version.
3. iden-q adopts it with a zero diff.

## Risks and trade-offs

A fixed shape of topic and queues does not fit every event design (FIFO, several topics). Mitigation: those are out of scope until a consumer needs them and then become a new change.

## Open questions

None that change what is built.

## Log

Written during the build; the archive step (4.2) completes it.

- The iden-q source was not readable in the build session (the repository scope is this library only), so task 1.1 is open. What is generic comes from `docs/discovery/composable-reference-architectures/03-architecture-fit.md`: in are the topic, queues, dead letter queues, filters and consumer event sources; out are the event names and their consumers.
- The CDK `SqsSubscription` adds a key policy statement for SNS with no condition. The package subscribes by hand and conditions the statement on `aws:SourceAccount`. `aws:SourceArn` on the queue ARN is tighter but creates a dependency cycle between the key and the queue.
- The CDK `SqsEventSource` grants five SQS actions; the Lambda poller needs three, so the package grants those three itself.
- Verified on 2026-12-10 from the AWS pages listed in `docs/domain-events.md`: retention 4 days default and 60 seconds to 14 days, visibility timeout up to 12 hours, six times the function timeout advised, `maxReceiveCount` of at least 5 advised for Lambda. This closes the "SQS maximum retention" gap of the discovery note.

### Closure (housekeeping, 2026-12-11)

- Merge: PR 38, commit `24ffbf1`.
- Release: shipped in `Version updated from 2.0.1 to 2.1.0` (commit `d1d722c`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder; none is invented here.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
