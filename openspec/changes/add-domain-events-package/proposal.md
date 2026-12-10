## Why

The event driven architecture needs a topic, queues with subscription filters, a dead letter queue and a bounded retry for each consumer. iden-q wrote this in 472 lines for its own events. The owner wants the event driven architecture reusable, and middlewares enter through it.

Provenance: C3 (S2), C4 (S3), Q4. Decisions approved at Gate B of `docs/discovery/composable-reference-architectures`.

## What Changes

- `packages/domain_events`: one topic, a queue per consumer with a subscription filter on an event type attribute, a dead letter queue and a `maxReceiveCount`, all required parameters.
- Consumer event source mapping with an explicit batch size.
- Queues are encrypted; the key is a parameter with the managed default stated.
- A dead letter queue depth alarm, opt in.
- Resource logical ids and names come from parameters.

## Capabilities

### New Capabilities
- `domain-events`: a topic, filtered queues with dead letter queues and consumer event sources as one reusable messaging package

### Modified Capabilities
None.

## Out of scope

- Event names, schemas and versioning: the consumer's contract.
- The consumers' code.
- Cross account delivery.
- Replay tooling.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.
- Any change in xtellaris: it is read only by decision of the owner (Q10, Q12).

## Consumer risk

Additive. A queue whose logical id changes is replaced and loses its messages; contained by the id parameters and the zero diff gate on adoption.

## Depends on

`add-serverless-stack-layout`.

Ready: yes
