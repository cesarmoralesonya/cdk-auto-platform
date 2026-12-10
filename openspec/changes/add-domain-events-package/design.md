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

Empty until the work starts; each task writes what it taught that this design did not say.
