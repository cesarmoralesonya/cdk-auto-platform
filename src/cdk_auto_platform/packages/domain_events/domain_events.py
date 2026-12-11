from enum import Enum
from typing import Mapping, Optional, Sequence

import jsii
from aws_cdk import Aws, Duration, Aspects, CfnResource, IAspect
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sqs as sqs
from constructs import Construct, IConstruct, IValidation

from cdk_auto_platform.models.events.consumer_spec import ConsumerSpec, DeadLetterAlarmSpec, check_construct_id
from cdk_auto_platform.modules.events.consumer_queue.infrastructure import ConsumerQueuePug, ConsumerQueueParams

# The three actions the Lambda poller needs: the sqs: actions of the AWS managed policy AWSLambdaSQSQueueExecutionRole
# (docs/domain-events.md, source 9). The CDK helper queue.grant_consume_messages adds two more, ChangeMessageVisibility
# and GetQueueUrl, which that policy does not list.
_CONSUME_ACTIONS = ("sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes")
_PATH_METADATA_KEY = "aws:cdk:path"
_DEFAULT_TOPIC_ID = "Topic"


class DomainEventsConstructPath(str, Enum):
    """Where the resources sit in the construct tree, which is what ``Metadata.aws:cdk:path`` reports.

    ``NESTED`` is the 2.5.0 behaviour: ``<id>/Topic/Resource``. ``HAND_BUILT`` drops the ``<id>`` level, so a topic
    reads ``Topic/Resource`` as it does when it is created directly in the caller's scope. Neither changes a logical id.
    """

    NESTED = "nested"
    HAND_BUILT = "hand_built"


class DomainEventsPollerGrant(str, Enum):
    """What ``connect`` grants the function on its queue.

    ``NARROW`` (default) grants ``sqs:ReceiveMessage``, ``sqs:DeleteMessage`` and ``sqs:GetQueueAttributes``.
    ``CDK_CONSUME_MESSAGES`` grants what ``queue.grant_consume_messages`` renders, which adds
    ``sqs:ChangeMessageVisibility`` and ``sqs:GetQueueUrl``; it exists so a product that deployed with that helper can
    adopt the package with no policy change (migration aid, see docs/domain-events.md).
    """

    NARROW = "narrow"
    CDK_CONSUME_MESSAGES = "cdk_consume_messages"


def _coerce(enum_type, argument: str, value: object, hint: str):
    valid = ", ".join(repr(m.value) for m in enum_type)
    raw = getattr(value, "value", value)
    if isinstance(raw, str):
        try:
            return enum_type(raw)
        except ValueError:
            pass
    raise ValueError(f"DomainEvents {argument} {raw!r} is not allowed. Pass one of {valid}: {hint}")


@jsii.implements(IAspect)
class _HandBuiltPaths:
    """Reports every resource under a DomainEvents without the ``<id>`` level, only where CDK wrote a path."""

    def __init__(self, owner: Construct) -> None:
        self._own = f"{owner.node.path}/"
        self._parent = f"{owner.node.scope.node.path}/"

    def visit(self, node: IConstruct) -> None:
        if not CfnResource.is_cfn_resource(node) or not node.node.path.startswith(self._own):
            return
        metadata = node.cfn_options.metadata
        if metadata and _PATH_METADATA_KEY in metadata:
            node.add_metadata(_PATH_METADATA_KEY, self._parent + node.node.path[len(self._own):])


def _owner_of(resource: Construct) -> Optional["DomainEvents"]:
    found = resource.node.scope
    while found is not None and not isinstance(found, DomainEvents):
        found = found.node.scope
    return found


@jsii.implements(IValidation)
class _PathCollisionValidation:
    """Refuses, at synth, a path a ``hand_built`` DomainEvents reports that another resource reports or owns too."""

    def __init__(self, owner: "DomainEvents") -> None:
        self._owner = owner

    def validate(self) -> list[str]:
        owner = self._owner
        mine = {
            r.cfn_options.metadata[_PATH_METADATA_KEY]: r
            for r in owner.node.find_all()
            if CfnResource.is_cfn_resource(r) and _PATH_METADATA_KEY in (r.cfn_options.metadata or {})
        }
        if not mine:
            return []
        problems = []
        for other in owner.node.scope.node.find_all():
            if other.node.path.startswith(f"{owner.node.path}/") or other is owner:
                continue
            effective = {other.node.path}
            if CfnResource.is_cfn_resource(other):
                effective.add((other.cfn_options.metadata or {}).get(_PATH_METADATA_KEY))
            for path in sorted(effective & set(mine)):
                rival = _owner_of(other)
                if rival is not None and rival.node.path < owner.node.path:
                    continue  # reported once, by the instance that sorts first
                who = f"DomainEvents {rival.node.path}" if rival is not None else f"the construct {other.node.path}"
                problems.append(
                    f"DomainEvents {owner.node.path} with construct_path='hand_built' reports {path}, which {who} "
                    "also reports or owns. Rename the other construct, give each instance its own topic_construct_id "
                    "and consumer construct ids, or pass construct_path='nested' (the default)."
                )
        return problems


def _validate(
    attribute: str,
    consumers: Sequence[ConsumerSpec],
    allow_no_consumers: bool,
    display_name: Optional[str],
    flags: Mapping[str, object],
) -> None:
    for name, value in {"allow_no_consumers": allow_no_consumers, **flags}.items():
        if not isinstance(value, bool):
            raise ValueError(f"{name} must be True or False, got {value!r}.")
    if display_name is not None and (not isinstance(display_name, str) or not display_name.strip()):
        raise ValueError(f"display_name must be a non blank string when given, got {display_name!r}.")
    if not isinstance(attribute, str) or not attribute.strip():
        raise ValueError("event_type_attribute must be the non blank name of the message attribute that carries the event type.")
    if not consumers and not allow_no_consumers:
        raise ValueError(
            "Declare at least one consumer: a topic with no queue delivers to nobody. "
            "Pass allow_no_consumers=True when the topic is meant to have no consumer."
        )
    names = [c.name for c in consumers]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ValueError(f"Duplicate consumer names: {dupes}. Each consumer needs its own name.")


def _validate_construct_ids(
    topic_construct_id: Optional[str],
    topic_logical_id: Optional[str],
    consumers: Sequence[ConsumerSpec],
    tls_only_policies: bool,
    alarm: Optional[DeadLetterAlarmSpec],
) -> None:
    if topic_construct_id is not None:
        check_construct_id("topic_construct_id", topic_construct_id)
        if not topic_logical_id:
            raise ValueError(
                f"topic_construct_id={topic_construct_id!r} changes the logical id of the topic: pin topic_logical_id "
                "to the deployed value."
            )
        if tls_only_policies:
            raise ValueError(
                f"topic_construct_id={topic_construct_id!r} also changes the logical id of the topic policy, which has "
                "no pin: pass tls_only_policies=False (the policy then does not exist) or drop topic_construct_id."
            )
    owners: dict[str, str] = {topic_construct_id or _DEFAULT_TOPIC_ID: "the topic"}
    for spec in consumers:
        stated = spec.construct_ids
        if stated.dead_letter_queue and tls_only_policies and not spec.ids.dead_letter_queue_policy:
            raise ValueError(
                f"construct_ids.dead_letter_queue={stated.dead_letter_queue!r} of consumer '{spec.name}' changes the "
                "logical id of the dead letter queue policy: pin ids.dead_letter_queue_policy, or pass "
                "tls_only_policies=False when that policy does not exist."
            )
        pairs = [
            (stated.queue or f"{spec.name}Queue", f"the queue of consumer '{spec.name}'"),
            (
                stated.dead_letter_queue or f"{spec.name}DeadLetterQueue",
                f"the dead letter queue of consumer '{spec.name}'",
            ),
        ]
        if alarm is not None:
            pairs.append((f"{spec.name}DeadLetterDepthAlarm", f"the alarm of consumer '{spec.name}'"))
        for construct_id, owner in pairs:
            if construct_id in owners:
                raise ValueError(
                    f"The construct id {construct_id!r} is used by {owners[construct_id]} and by {owner}: "
                    "construct ids must be unique inside one DomainEvents. State another one in construct_ids."
                )
            owners[construct_id] = owner


def _window(seconds: Optional[int]) -> Optional[Duration]:
    return None if seconds is None else Duration.seconds(seconds)


def _override(resource: Construct, logical_id: Optional[str]) -> None:
    if logical_id:
        resource.node.default_child.override_logical_id(logical_id)


class DomainEvents(Construct):
    """One topic and, per consumer, a filtered queue with a dead letter queue and an optional event source.

    Delivery is at least once, so consumers must be idempotent; the package cannot enforce that. It grants
    nothing to publish: whoever may publish receives that grant from the consumer of the package. A function
    that republishes to the topic it consumes is an anti pattern (a loop that no retry count bounds).
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        event_type_attribute: str,
        consumers: Sequence[ConsumerSpec],
        topic_name: Optional[str] = None,
        topic_logical_id: Optional[str] = None,
        encryption_key: Optional[kms.IKey] = None,
        dead_letter_alarm: Optional[DeadLetterAlarmSpec] = None,
        display_name: Optional[str] = None,
        allow_no_consumers: bool = False,
        tls_only_policies: bool = True,
        sqs_managed_encryption: bool = True,
        construct_path: DomainEventsConstructPath | str = DomainEventsConstructPath.NESTED,
        poller_grant: DomainEventsPollerGrant | str = DomainEventsPollerGrant.NARROW,
        topic_construct_id: Optional[str] = None,
    ) -> None:
        super().__init__(scope, construct_id)
        path_mode = _coerce(
            DomainEventsConstructPath, "construct_path", construct_path,
            "'nested' keeps the 2.5.0 paths, 'hand_built' reports the resources without the id of the DomainEvents.",
        )
        self._poller_grant = _coerce(
            DomainEventsPollerGrant, "poller_grant", poller_grant,
            "'narrow' grants three actions, 'cdk_consume_messages' what queue.grant_consume_messages renders.",
        )
        flags = {"tls_only_policies": tls_only_policies, "sqs_managed_encryption": sqs_managed_encryption}
        _validate(event_type_attribute, consumers, allow_no_consumers, display_name, flags)
        _validate_construct_ids(topic_construct_id, topic_logical_id, consumers, tls_only_policies, dead_letter_alarm)
        self.event_type_attribute = event_type_attribute
        self._tls_only = tls_only_policies
        self._managed_encryption = sqs_managed_encryption
        self.topic = sns.Topic(
            self,
            topic_construct_id or _DEFAULT_TOPIC_ID,
            topic_name=topic_name,
            display_name=display_name,
            enforce_ssl=tls_only_policies,
        )
        _override(self.topic, topic_logical_id)
        self.queues: dict[str, sqs.Queue] = {}
        self.dead_letter_queues: dict[str, sqs.Queue] = {}
        self.alarms: dict[str, cloudwatch.Alarm] = {}
        self._specs: dict[str, ConsumerSpec] = {c.name: c for c in consumers}
        self._connected: set[str] = set()
        for spec in consumers:
            self._add_consumer(spec, spec.encryption_key or encryption_key, dead_letter_alarm)
        if path_mode is DomainEventsConstructPath.HAND_BUILT:
            # An aspect, not a pass here: the tree is open (the queue Policy child appears on first use).
            Aspects.of(self).add(_HandBuiltPaths(self))
            self.node.add_validation(_PathCollisionValidation(self))

    def _add_consumer(self, spec: ConsumerSpec, key: Optional[kms.IKey], alarm: Optional[DeadLetterAlarmSpec]) -> None:
        pug = ConsumerQueuePug(
            self,
            ConsumerQueueParams(
                spec, key, tls_only_policies=self._tls_only, sqs_managed_encryption=self._managed_encryption
            ),
        )
        queue, dead = pug.play(), pug.dead_letter_queue
        self.queues[spec.name], self.dead_letter_queues[spec.name] = queue, dead
        self._subscribe(spec, queue, dead)
        if alarm is not None:
            self.alarms[spec.name] = self._alarm(spec, dead, alarm)
        if spec.function is not None:
            self.connect(spec.name, spec.function)

    def _subscribe(self, spec: ConsumerSpec, queue: sqs.Queue, dead: sqs.Queue) -> None:
        """Subscribe by hand: the CDK helper adds a key policy statement for SNS with no condition."""
        created = sns.Subscription(
            queue,
            spec.construct_ids.subscription or "Subscription",
            topic=self.topic,
            protocol=sns.SubscriptionProtocol.SQS,
            endpoint=queue.queue_arn,
            raw_message_delivery=spec.raw_message_delivery,
            filter_policy={self.event_type_attribute: sns.SubscriptionFilter.string_filter(allowlist=list(spec.event_types))},
        )
        queue.add_to_resource_policy(
            iam.PolicyStatement(
                actions=["sqs:SendMessage"],
                principals=[iam.ServicePrincipal("sns.amazonaws.com")],
                resources=[queue.queue_arn],
                conditions={"ArnEquals": {"aws:SourceArn": self.topic.topic_arn}},
            )
        )
        if queue.encryption_master_key is not None:
            queue.encryption_master_key.add_to_resource_policy(
                iam.PolicyStatement(
                    actions=["kms:Decrypt", "kms:GenerateDataKey"],
                    principals=[iam.ServicePrincipal("sns.amazonaws.com")],
                    resources=["*"],
                    # aws:SourceArn with the queue ARN would make the key policy and the queue depend on each other
                    conditions={"StringEquals": {"aws:SourceAccount": Aws.ACCOUNT_ID}},
                )
            )
        ids = spec.ids
        queue_policy = queue.node.find_child("Policy")
        # SNS must not start delivering before the queue accepts it: fix the creation order.
        created.node.add_dependency(queue_policy)
        _override(created, ids.subscription)
        _override(queue_policy, ids.queue_policy)
        dead_policy = dead.node.try_find_child("Policy")
        if dead_policy is None and ids.dead_letter_queue_policy:
            raise ValueError(
                f"ids.dead_letter_queue_policy of consumer '{spec.name}' is set but no dead letter queue policy "
                "exists: the policy is the TLS only one, so it needs tls_only_policies=True."
            )
        if dead_policy is not None:
            _override(dead_policy, ids.dead_letter_queue_policy)

    def _alarm(self, spec: ConsumerSpec, dead: sqs.Queue, options: DeadLetterAlarmSpec) -> cloudwatch.Alarm:
        alarm = cloudwatch.Alarm(
            self,
            f"{spec.name}DeadLetterDepthAlarm",
            metric=dead.metric_approximate_number_of_messages_visible(period=options.period, statistic="Maximum"),
            threshold=options.threshold,
            evaluation_periods=options.evaluation_periods,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            alarm_description=f"Messages are waiting in the dead letter queue of the consumer {spec.name}",
        )
        if options.alarm_topic is not None:
            alarm.add_alarm_action(cw_actions.SnsAction(options.alarm_topic))
        _override(alarm, spec.ids.alarm)
        return alarm

    def connect(self, consumer_name: str, function: lambda_.IFunction) -> None:
        """Read the consumer queue with the function: an event source mapping and the grants of poller_grant.

        Put the function in the same stack as the queue, or in a stack that reads the queue by name; a direct
        reference across stacks makes CDK add an export, which the serverless layout refuses.
        """
        spec = self._specs.get(consumer_name)
        if spec is None:
            raise ValueError(f"Consumer '{consumer_name}' is unknown. Declared consumers: {sorted(self._specs)}.")
        if consumer_name in self._connected:
            raise ValueError(f"Consumer '{consumer_name}' already has a function; a queue is read by one function.")
        self._check_timeout(spec, function)
        queue = self.queues[consumer_name]
        mapping_id = spec.construct_ids.event_source_mapping or f"{consumer_name}Mapping"
        if function.node.try_find_child(mapping_id) is not None:
            raise ValueError(
                f"The function already has a construct '{mapping_id}', so the event source mapping of consumer "
                f"'{consumer_name}' cannot use that id: state another construct_ids.event_source_mapping."
            )
        mapping = function.add_event_source_mapping(
            mapping_id,
            event_source_arn=queue.queue_arn,
            batch_size=spec.batch_size,
            report_batch_item_failures=spec.report_batch_item_failures or None,
            max_concurrency=spec.max_concurrency,
            max_batching_window=_window(spec.max_batching_window),
        )
        if self._poller_grant is DomainEventsPollerGrant.CDK_CONSUME_MESSAGES:
            queue.grant_consume_messages(function)  # also grants decrypt on the key of the queue
        else:
            queue.grant(function, *_CONSUME_ACTIONS)
            if queue.encryption_master_key is not None:
                queue.encryption_master_key.grant_decrypt(function)
        _override(mapping, spec.ids.event_source_mapping)
        self._connected.add(consumer_name)

    @staticmethod
    def _check_timeout(spec: ConsumerSpec, function: lambda_.IFunction) -> None:
        timeout = getattr(function, "timeout", None)
        if timeout is not None and timeout.to_seconds() > spec.visibility_timeout.to_seconds():
            raise ValueError(
                f"visibility_timeout of consumer '{spec.name}' ({int(spec.visibility_timeout.to_seconds())} s) is "
                f"shorter than the function timeout ({int(timeout.to_seconds())} s); Lambda refuses the mapping. "
                "AWS advises at least six times the function timeout."
            )
