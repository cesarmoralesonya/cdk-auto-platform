## ADDED Requirements

### Requirement: The default layout is the 2.5.0 one
`DomainEvents` SHALL, without `construct_path`, `topic_construct_id`, `construct_ids` and `poller_grant`, or with `"nested"` and `"narrow"`, synthesise exactly the template 2.5.0 produced, including `Metadata.aws:cdk:path`.

#### Scenario: Default equals 2.5.0
- **WHEN** a `DomainEvents` with two consumers and a connected function is synthesised with path metadata enabled and no new option
- **THEN** the template equals the pinned 2.5.0 one, with the topic at `<stack>/<id>/Topic/Resource`

#### Scenario: Defaults named explicitly
- **WHEN** the same fixture passes `construct_path="nested"` and `poller_grant="narrow"`
- **THEN** its template equals the one without the arguments

### Requirement: The hand built construct path can be restored
`DomainEvents` SHALL accept `construct_path="hand_built"` and report every resource it owns without the `<id>` level, only where CDK already wrote the path.

#### Scenario: Paths of one consumer
- **WHEN** a `DomainEvents` with id `Events` and a consumer `orders` is created with `construct_path="hand_built"` in stack `S` with path metadata enabled
- **THEN** the topic is at `S/Topic/Resource`, the queue at `S/ordersQueue/Resource`, the dead letter queue at `S/ordersDeadLetterQueue/Resource`, the queue policy at `S/ordersQueue/Policy/Resource` and the subscription at `S/ordersQueue/Subscription/Resource`

#### Scenario: The alarm and the topic policy follow
- **WHEN** the same construct has a dead letter alarm and `tls_only_policies=True`
- **THEN** the alarm is at `S/ordersDeadLetterDepthAlarm/Resource` and the topic policy at `S/Topic/Policy/Resource`

#### Scenario: A resource added later is rewritten too
- **WHEN** a policy is added to a queue of the construct after construction
- **THEN** its path also lacks the `Events` level

#### Scenario: No path metadata, none added
- **WHEN** the same fixture is synthesised without path metadata
- **THEN** the template equals the one without the option and carries no `Metadata`

### Requirement: The adopter can state the construct ids of a deployed layout
`DomainEvents` SHALL accept `topic_construct_id`, and `ConsumerSpec` SHALL accept `construct_ids` with `queue`, `dead_letter_queue`, `subscription` and `event_source_mapping`, each defaulting to the 2.5.0 id (`Topic`, `{name}Queue`, `{name}DeadLetterQueue`, `Subscription`, `{name}Mapping`). With `construct_path="hand_built"` the paths SHALL then equal the ones of a hand built stack that uses those ids.

#### Scenario: A measured product layout
- **WHEN** a `DomainEvents` with id `iam-events`, `construct_path="hand_built"` and `topic_construct_id="iam-topic"` has a consumer `communications-auth-consumes-iam` with queue id `communications-auth-consumes-iam-queue`, dead letter queue id `communications-auth-consumes-iam-dlq` and subscription id `iamtopicuniqueid`, all logical ids pinned, in stack `S`
- **THEN** the topic is at `S/iam-topic/Resource`, the queue at `S/communications-auth-consumes-iam-queue/Resource`, the dead letter queue at `S/communications-auth-consumes-iam-dlq/Resource`, the queue policy at `S/communications-auth-consumes-iam-queue/Policy/Resource` and the subscription at `S/communications-auth-consumes-iam-queue/iamtopicuniqueid/Resource`

#### Scenario: The mapping id
- **WHEN** a consumer sets `construct_ids.event_source_mapping="SqsEventSource:abc"` and a function is connected
- **THEN** the mapping is at `<function path>/SqsEventSource:abc/Resource`, and without it at `<function path>/{name}Mapping/Resource` as in 2.5.0

#### Scenario: Equality with a hand built reference
- **WHEN** the fixture of the previous scenario is compared with a hand built stack of the same resources and ids, `Metadata` included
- **THEN** the two sets of resources are equal

#### Scenario: An id without its pin
- **WHEN** `topic_construct_id`, `construct_ids.queue`, `construct_ids.dead_letter_queue`, `construct_ids.subscription` or `construct_ids.event_source_mapping` is set while the matching logical id (`topic_logical_id`, `ids.queue`, `ids.queue_policy` and `ids.subscription`, `ids.dead_letter_queue` and, when that policy exists, `ids.dead_letter_queue_policy`, `ids.subscription`, `ids.event_source_mapping`) is not pinned
- **THEN** construction raises naming the construct id and the pin to add, because the logical id would change

#### Scenario: Topic id with the topic policy
- **WHEN** `topic_construct_id` is set and `tls_only_policies=True`
- **THEN** construction raises, because the topic policy logical id would change and has no pin

#### Scenario: Blank, path like or repeated id
- **WHEN** a construct id is blank, not a string, contains `/`, or two consumers state the same queue or dead letter queue id
- **THEN** construction raises naming the field and the duplicate

### Requirement: The option never changes a logical id, a property or a grant
`construct_path` SHALL NOT change any logical id, any resource property or any grant. A stated construct id SHALL NOT change a logical id that is pinned.

#### Scenario: Logical ids unchanged
- **WHEN** the same fixture is created with and without `construct_path="hand_built"`, with and without id pins
- **THEN** the set of logical ids is identical in each pair

#### Scenario: Only the path metadata differs
- **WHEN** the two templates are compared after removing `Metadata`
- **THEN** they are equal

#### Scenario: Pinned ids survive stated construct ids
- **WHEN** all construct ids of a consumer are stated and every logical id is pinned
- **THEN** every logical id equals the pinned one

### Requirement: An unknown or colliding path configuration fails closed
`DomainEvents` SHALL refuse an unknown `construct_path`, and a `"hand_built"` path owned by another construct, saying what to do.

#### Scenario: Unknown value
- **WHEN** `construct_path` is any value other than `"nested"` or `"hand_built"`, including `None`, an empty string or a non string
- **THEN** construction raises a `ValueError` that names `construct_path` and both accepted values

#### Scenario: A sibling owns the path
- **WHEN** the caller's scope already holds a construct at a path a `hand_built` `DomainEvents` is about to report
- **THEN** synth fails naming the colliding path and saying to rename the sibling or use `"nested"`

#### Scenario: Two instances reporting one path
- **WHEN** two `hand_built` `DomainEvents` in the same scope report the same path (for example both with the default topic id `Topic`)
- **THEN** synth fails naming both ids and the shared path

#### Scenario: Two instances with distinct ids
- **WHEN** four `hand_built` `DomainEvents` in one scope each state a distinct `topic_construct_id` and distinct consumer ids
- **THEN** synth succeeds and every path is distinct

### Requirement: The poller grant is chosen by name
`DomainEvents` SHALL accept `poller_grant`, one of `"narrow"` (default) and `"cdk_consume_messages"`. With `"narrow"` the function receives exactly `sqs:ReceiveMessage`, `sqs:DeleteMessage` and `sqs:GetQueueAttributes` on its queue. With `"cdk_consume_messages"` it receives exactly what `queue.grant_consume_messages` renders. Any other value SHALL raise naming both.

#### Scenario: Narrow by default
- **WHEN** a function is connected without `poller_grant`
- **THEN** its policy statement has the three actions and equals the 2.5.0 one

#### Scenario: The product's grant
- **WHEN** `poller_grant="cdk_consume_messages"` is passed
- **THEN** the statement equals the one of a queue created by hand and granted with `grant_consume_messages`, with the same actions in the same order, and it names no resource other than that queue

#### Scenario: With a key
- **WHEN** the consumer has an encryption key and `poller_grant="cdk_consume_messages"`
- **THEN** the function policy holds no duplicate `kms:Decrypt` statement compared with the hand built reference

#### Scenario: Unknown value
- **WHEN** `poller_grant="wide"` is passed
- **THEN** construction raises and lists `narrow` and `cdk_consume_messages`

#### Scenario: The grant never reaches the dead letter queue
- **WHEN** either value is used
- **THEN** no statement names the dead letter queue
