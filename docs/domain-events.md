# Domain events package

`cdk_auto_platform.packages.domain_events.DomainEvents` creates one SNS topic and, for every consumer, a queue
filtered on an event type attribute, a dead letter queue with a bounded redrive, and optionally the event source
mapping of the function that reads the queue. Event names, schemas, versioning and the consumers' code are the
consumer's contract and stay outside the package.

```python
from aws_cdk import Duration
from cdk_auto_platform.packages.domain_events import ConsumerSpec, DeadLetterAlarmSpec, DomainEvents

events = DomainEvents(
    self,
    "Events",
    topic_name="acme-orders",
    event_type_attribute="event_type",
    consumers=[
        ConsumerSpec(
            name="billing",
            event_types=("order.created", "order.paid"),
            max_receive_count=5,
            batch_size=10,
            visibility_timeout=Duration.seconds(180),
            function=billing_fn,
        )
    ],
    dead_letter_alarm=DeadLetterAlarmSpec(alarm_topic=ops_topic),
)
```

## Delivery is at least once

SQS standard queues deliver every message at least once and can deliver a copy twice or out of order (source 3).
**Consumers must be idempotent.** The package cannot enforce that; it only bounds how many times a failing message
is retried.

## Parameters

| Parameter | Default | Meaning |
|---|---|---|
| `event_type_attribute` | required | Name of the SNS message attribute that carries the event type. The publisher sets it on every message; a message without it matches no filter and is delivered to nobody. |
| `consumers` | required, at least one unless `allow_no_consumers` | `ConsumerSpec` list. Names must be unique. |
| `allow_no_consumers` | false | `True` accepts an empty `consumers` list: the topic exists and no queue is created. The default keeps the check that catches an empty list by mistake. The package still grants nothing to publish. |
| `topic_name`, `topic_logical_id` | generated | Physical name and logical id of the topic. |
| `display_name` | none | The topic `DisplayName`, for example `iam domain events`. A non blank string; left out of the template when not given. |
| `tls_only_policies` | true | `False` removes the deny statements for plain HTTP: the topic policy and the dead letter queue policy disappear and the consumer queue policy keeps only the SNS allow statement. Migration aid, see below. |
| `sqs_managed_encryption` | true | `False` leaves a queue without a key unencrypted and omits `SqsManagedSseEnabled`. A KMS key, when given, still encrypts. Migration aid, see below. |
| `construct_path` (since 2.6.0) | `"nested"` | `"hand_built"` reports every resource the construct owns without the `<id>` level in `Metadata.aws:cdk:path`. Migration aid, see "Matching a hand built layout". Also accepts `DomainEventsConstructPath`. |
| `topic_construct_id` (since 2.6.0) | `Topic` | The construct id of the topic inside the construct. Needs `topic_logical_id` and `tls_only_policies=False`. |
| `poller_grant` (since 2.6.0) | `"narrow"` | What `connect` grants the function on its queue: `"narrow"` (three actions) or `"cdk_consume_messages"` (what `queue.grant_consume_messages` renders, five actions). Migration aid, see below. Also accepts `DomainEventsPollerGrant`. |
| `encryption_key` | SQS managed key | Key for every queue that has no key of its own. |
| `dead_letter_alarm` | none (no alarm) | A `DeadLetterAlarmSpec` creates one depth alarm per dead letter queue. |

`ConsumerSpec`:

| Field | Default | Meaning |
|---|---|---|
| `name` | required | Prefix of the construct ids and key of the dictionaries on `DomainEvents`. |
| `event_types` | required | Non empty, unique, non blank. The subscription filter allows exactly these values. |
| `max_receive_count` | required | Receives before a message moves to the dead letter queue. Integer, at least 1. AWS recommends at least 5 when Lambda reads the queue, so a throttled batch gets a few chances (source 5). |
| `batch_size` | required | Messages per invocation, 1 to 10. Larger Lambda batches for standard queues need a batching window (source 4), which the package does not expose. |
| `visibility_timeout` | required | 1 second to 12 hours (source 2). Must be at least the function timeout; AWS advises six times it (source 4). |
| `retention` | 4 days | The SQS default; 60 seconds to 14 days (source 1). |
| `dead_letter_retention` | 14 days | The SQS maximum (source 1). Must be at least `retention`: the retention clock of a message keeps running from its first send. |
| `queue_name`, `dead_letter_queue_name` | generated | Physical names. |
| `encryption_key` | package key, else SQS managed | A KMS key for both queues of the consumer. |
| `function` | none | The function that reads the queue. Wire it later with `events.connect(name, function)`. |
| `report_batch_item_failures` | false | Passes `ReportBatchItemFailures`; the function must return `batchItemFailures`. Off keeps today's whole batch retry. |
| `max_concurrency` | none | Maximum concurrency of the mapping, 2 to 1000. |
| `raw_message_delivery` | false | Delivers the message body without the SNS envelope. |
| `max_batching_window` | none | Seconds Lambda gathers records before it invokes, 0 to 300, as `MaximumBatchingWindowInSeconds` of the mapping. An integer; out of range raises naming the field. |
| `ids` | none | `ConsumerIds`: logical ids of the queue, dead letter queue, their queue policies, the subscription, the mapping and the alarm. |
| `construct_ids` (since 2.6.0) | none | `ConsumerConstructIds`: the construct ids of the queue (`{name}Queue`), dead letter queue (`{name}DeadLetterQueue`), subscription (`Subscription`, a child of the queue) and event source mapping (`{name}Mapping`, a child of the function). Each stated id needs its logical ids pinned in `ids`, see below. |

`DeadLetterAlarmSpec`: `threshold` (default 1), `evaluation_periods` (default 1), `period` (default 5 minutes),
`alarm_topic` (default none: the alarm only changes state). The metric is `ApproximateNumberOfMessagesVisible` of the
dead letter queue, maximum over the period; missing data is not breaching, because SQS stops reporting for a queue
that has been idle (source 6: metrics are emitted only while the queue is active).

## Security rules

| Rule | Behaviour |
|---|---|
| Encryption | Both queues of a consumer are encrypted: the SQS managed key by default, the given KMS key otherwise. Only `sqs_managed_encryption=False` removes the managed key, and only for a queue without a KMS key. The topic is not encrypted by the package. |
| TLS only | Queues and the topic deny requests without TLS, unless `tls_only_policies=False`. |
| Subscription order | Each subscription depends on its queue policy (`DependsOn`), so SNS never subscribes before the queue accepts it. Always on; consumers see one added `DependsOn` line per subscription, no replacement. |
| Who may publish | Nothing. The package adds no `sns:Publish` grant and no allow statement on the topic policy. The adopter grants it to each publisher, with the narrowest resource, `topic.topic_arn`. |
| Who may send to a queue | Only SNS, only for the topic of the package (`aws:SourceArn`). |
| Who may read a queue | The function given to `connect`, with `sqs:ReceiveMessage`, `sqs:DeleteMessage` and `sqs:GetQueueAttributes` on that queue, which is what the Lambda poller calls (source 9). With a key, also `kms:Decrypt` on it. Nothing on the dead letter queue. `poller_grant="cdk_consume_messages"` adds `sqs:ChangeMessageVisibility` and `sqs:GetQueueUrl` on the same queue, see below. |
| Key policy | With a given key the package adds one statement: SNS may `kms:Decrypt` and `kms:GenerateDataKey` for messages of this account (`aws:SourceAccount`). The queue ARN would be tighter but makes the key policy and the queue depend on each other. A key from another stack or imported cannot be edited by CDK: add the statement to it yourself. |
| Exports | None. Place the function in the stack of the queue, or read the queue by name; a direct reference across stacks makes CDK add an export, which the serverless layout refuses. |

Anti pattern: a consumer that publishes to the topic it consumes. A filtered queue and a retry count bound failures,
not a loop that keeps producing new messages. The package grants no publish, so the loop needs a grant you wrote.

## Hardening flags are a migration aid

`tls_only_policies` and `sqs_managed_encryption` exist so a product that deployed without those policies can adopt the
package with no template change, then turn hardening on in a pull request of its own. Both default to true, which is
the 2.4.0 output. Passing false is visible in the consumer template diff and weakens that consumer: plain HTTP
requests are no longer denied and a queue without a key is not encrypted at rest. Remove the flags once hardening is on.
`ids.dead_letter_queue_policy` needs `tls_only_policies=True`, because that policy is the TLS only one; setting both
raises.

## The poller grant is a migration aid too

Decision E7 accepted the narrower poller grant (three actions) as "the one" accepted difference of an adoption. The
measurement of library 2.5.0 against the first adopter showed that was not one difference: the adopter's role policies
come from `queue.grant_consume_messages`, which adds `sqs:ChangeMessageVisibility` and `sqs:GetQueueUrl`, so each of the
16 consumer role policies per stack differs, and the infra diff allowlist matches one exact (stack, logical id) pair per
entry. The owner reopened E7 on 2026-12-11 and chose option A: `poller_grant="cdk_consume_messages"` calls
`queue.grant_consume_messages(function)`, so the statement equals the adopter's, action for action and in CDK's order,
and a CDK change shows up as a failing equality test instead of silent drift. The default stays `"narrow"`.

Which actions the poller needs (read on 2026-12-11, source 9): the AWS managed policy
`AWSLambdaSQSQueueExecutionRole` (version v1, edited June 14, 2018) lists `sqs:ReceiveMessage`,
`sqs:DeleteMessage` and `sqs:GetQueueAttributes` and no other `sqs:` action; the Lambda page adds `kms:Decrypt` for an
encrypted queue (source 4). `sqs:ChangeMessageVisibility` and `sqs:GetQueueUrl` appear in neither, so the narrow set is
what AWS documents for the poller. AWS documents neither extra action as a poller need; both are scoped to the consumer's own
queue ARN and equal what the adopter has already deployed. With a key, `grant_consume_messages` also grants decrypt, so
`connect` does not call `grant_decrypt` a second time and the policy holds one `kms:Decrypt` statement under either value.
`cdk_consume_messages` is a migration aid only: remove it from the consumer's call in its own hardening pull request, the one that sets `narrow` again, as soon as the adoption is deployed and the diff is clean.
The product removes the flag in its own hardening pull request, where narrowing the grant is a visible diff of 16
policies per stack, the same pattern as the two flags above. The library keeps the option, because removing a published
option is a breaking change.

## Matching a hand built layout

`construct_path="hand_built"` and the stated construct ids exist so a product that wrote its resources by hand
(`sns.Topic`, `sqs.Queue`, `SqsSubscription`, `SqsEventSource` in its own scope) can adopt the package and see no
difference in `Metadata.aws:cdk:path`, which its infra diff compares. Measured on 2026-12-11 against the first adopter
(dev; prod has the same shape): 84 path differences per environment, 68 in nested resources (16 queues, 16 dead letter
queues, 16 queue policies, 16 subscriptions, 4 topics) that differ by the `<id>` level and by the child construct id, and
16 event source mappings that differ only by the child id under the function (`SqsEventSource:<unique id of the queue>`
against `{name}Mapping`).

| Option | What it does |
|---|---|
| `construct_path="hand_built"` | An aspect rewrites `Metadata.aws:cdk:path` of every resource under the construct, including ones added after construction (the queue `Policy` child appears on first use), so `<id>/Topic/Resource` reads `Topic/Resource`. It writes a path only where CDK already wrote one: with path metadata off the template has no `Metadata`. It changes no logical id, property or grant. |
| `topic_construct_id`, `ConsumerSpec.construct_ids` (since 2.6.0) | Real construct ids of the tree, not a metadata rewrite, because the logical id of an unpinned resource and the child path derive from them. Defaults are the 2.5.0 ids. |

Refusals (fail closed):

- An unknown `construct_path` or `poller_grant` raises, naming both accepted values.
- A stated construct id needs its logical ids pinned, because the logical id derives from the path and a changed logical
  id replaces the resource: `queue` needs `ids.queue`, `ids.queue_policy` and `ids.subscription` (the subscription is a
  child of the queue, so its logical id changes with it); `dead_letter_queue` needs `ids.dead_letter_queue` and, while
  the TLS policy exists, `ids.dead_letter_queue_policy`; `subscription` needs `ids.subscription`; `event_source_mapping`
  needs `ids.event_source_mapping`; `topic_construct_id` needs `topic_logical_id` and `tls_only_policies=False`, because
  the topic policy has no pin. A construct id must be a non blank string without `/`.
- Two stated ids that collide inside one `DomainEvents`, or a mapping id already present on the function, raise at
  construction.
- With `hand_built`, synth fails when another construct or another `hand_built` `DomainEvents` in the same scope reports
  the same path, naming the path and both owners. A product with several instances in one stack (the measured one has
  four, one per producer domain) gives each its own `topic_construct_id` and its own consumer construct ids.

The mapping id embeds the unique id of the adopter's queue (an opaque suffix the library cannot derive), so the adopter
states it as a literal; a typo shows as a path difference in the infra diff, never as a resource change, because the
logical id is pinned. The tests prove the library paths equal a stack written with the CDK helpers, row by row, for 16
consumers over four producers.

## Adopting with a zero diff

Pass every id and name the deployed stack already has: `topic_logical_id`, `topic_name`, and per consumer
`ConsumerSpec.ids` and the queue names. A queue whose logical id changes is replaced and loses its messages.
Run the synth diff of your stack before and after, and expect no resource change.

## Operations

- Observable: the dead letter queue depth alarm (opt in).
- Rollback: revert the version and keep the ids.
- Post check: send a message the consumer rejects `max_receive_count` times; it must appear in the dead letter queue.
- Cost: SQS standard bills each 64 KB chunk of a request as one request (source 7). The SNS price was not verified;
  read it on the live pricing page.

## IAM simulation (the owner runs these)

Replace the ARNs with the deployed ones. `ROLE` is the execution role of the consumer function. The commands apply to
both values of `poller_grant`; with `cdk_consume_messages` also run the extra check after the three below.

```bash
# Allowed: the three actions on the consumer queue
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ReceiveMessage sqs:DeleteMessage sqs:GetQueueAttributes \
  --resource-arns "$QUEUE_ARN" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table

# Denied: sending to the queue, reading the dead letter queue, publishing to the topic
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:SendMessage sns:Publish \
  --resource-arns "$QUEUE_ARN" "$TOPIC_ARN" --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ReceiveMessage --resource-arns "$DLQ_ARN" \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table
```

Expected: the first command prints `allowed` three times; every row of the other two prints `implicitDeny`.

```bash
# poller_grant="cdk_consume_messages" only: the two extra actions are allowed on the queue and denied on the dead letter queue
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ChangeMessageVisibility sqs:GetQueueUrl \
  --resource-arns "$QUEUE_ARN" "$DLQ_ARN" --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
```

Expected: `allowed` for both actions on the queue and `implicitDeny` for both on the dead letter queue. With `narrow`
all four rows print `implicitDeny`.

The hardening options do not change the publisher or the poller grants. The commands that prove it, for a
publisher role and for the poller, are in `openspec/changes/add-domain-events-adoption-options/iam-simulation.md`.

## Sources (read on 2026-12-10)

1. SQS message quotas, retention default 4 days, 60 seconds to 14 days: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/quotas-messages.html
2. SQS visibility timeout, default 30 seconds, 12 hour maximum: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html
3. SQS standard queues, at least once delivery: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues.html
4. Lambda with SQS, batch size, visibility timeout of six times the function timeout, maximum concurrency: https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html
5. Same page, `maxReceiveCount` of at least 5.
6. CloudWatch metrics of SQS: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html
7. SQS pricing, 64 KB chunks, 1 to 10 messages per request: https://aws.amazon.com/sqs/pricing/ (from `docs/discovery/composable-reference-architectures/02-nonfunctional.md`, not re-read)
8. SQS key policy for SNS sources, `aws:SourceArn` and `aws:SourceAccount`: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-key-management.html

Sources 1 to 6 and 8 were read from the pages on the date above. The 64 KB figure of source 7 was not re-read in this
change; check it before relying on it.
9. AWS managed policy `AWSLambdaSQSQueueExecutionRole`, version v1: `sqs:ReceiveMessage`, `sqs:DeleteMessage`, `sqs:GetQueueAttributes` and the CloudWatch Logs actions, read on 2026-12-11: https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AWSLambdaSQSQueueExecutionRole.html
