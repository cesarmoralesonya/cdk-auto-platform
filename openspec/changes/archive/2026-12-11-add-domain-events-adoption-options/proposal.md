## Why

`DomainEvents` cannot reproduce what `iden-q-tx-platform` deploys: a topic with no consumer, the topic display name, the
5 second batching window and the dependency of a subscription on its queue policy; and it adds TLS only policies and SQS
managed encryption that the product does not have. The owner chose opt-in options so the product keeps its exact output,
with hardening as a separate opt-in (Q2).

Provenance: G2 and the property table of `iden-q-tx-platform/openspec/changes/adopt-domain-events-package/design.md`.

## What Changes

- Options on the topic and consumer specs: a topic with zero consumers, `display_name`, `max_batching_window`.
- A dependency from each subscription to its queue policy, always on (it removes an ordering risk and changes no property).
- Two flags, `tls_only_policies` and `sqs_managed_encryption`, default true so 2.4.0 output is kept; the product passes false until its own hardening pull request.
- The poller grant is not made optional (decision E7).

## Capabilities

### New Capabilities
- `domain-events-options`: options that let `DomainEvents` reproduce an existing deployment

### Modified Capabilities
None.

## Out of scope

- The tx-platform adoption.
- The missing event type attribute alarm (a design of its own, open in the adoption change).
- Changing the 2.4.0 defaults.

## Consumer risk

Defaults keep 2.4.0. The subscription dependency adds a `DependsOn` to existing consumers' templates: a one line change in
CloudFormation with no replacement; the test names it and the release notes say so.

## Depends on

Nothing.

Ready: yes
