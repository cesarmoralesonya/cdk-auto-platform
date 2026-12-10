from typing import Mapping, Optional, Sequence

from aws_cdk import Aws
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sqs as sqs
from constructs import Construct

from cdk_auto_platform.models.events.consumer_spec import ConsumerSpec, DeadLetterAlarmSpec
from cdk_auto_platform.modules.events.consumer_queue.infrastructure import ConsumerQueuePug, ConsumerQueueParams

# The three actions the Lambda poller needs (the AWSLambdaSQSQueueExecutionRole set). The CDK helper would add
# two more (ChangeMessageVisibility, GetQueueUrl) that the event source mapping never calls.
_CONSUME_ACTIONS = ("sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes")


def _validate(attribute: str, consumers: Sequence[ConsumerSpec]) -> None:
    if not isinstance(attribute, str) or not attribute.strip():
        raise ValueError("event_type_attribute must be the non blank name of the message attribute that carries the event type.")
    if not consumers:
        raise ValueError("Declare at least one consumer: a topic with no queue delivers to nobody.")
    names = [c.name for c in consumers]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ValueError(f"Duplicate consumer names: {dupes}. Each consumer needs its own name.")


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
    ) -> None:
        super().__init__(scope, construct_id)
        _validate(event_type_attribute, consumers)
        self.event_type_attribute = event_type_attribute
        self.topic = sns.Topic(self, "Topic", topic_name=topic_name, enforce_ssl=True)
        _override(self.topic, topic_logical_id)
        self.queues: dict[str, sqs.Queue] = {}
        self.dead_letter_queues: dict[str, sqs.Queue] = {}
        self.alarms: dict[str, cloudwatch.Alarm] = {}
        self._specs: dict[str, ConsumerSpec] = {c.name: c for c in consumers}
        self._connected: set[str] = set()
        for spec in consumers:
            self._add_consumer(spec, spec.encryption_key or encryption_key, dead_letter_alarm)

    def _add_consumer(self, spec: ConsumerSpec, key: Optional[kms.IKey], alarm: Optional[DeadLetterAlarmSpec]) -> None:
        pug = ConsumerQueuePug(self, ConsumerQueueParams(spec, key))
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
            "Subscription",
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
        _override(created, ids.subscription)
        _override(queue.node.find_child("Policy"), ids.queue_policy)
        _override(dead.node.find_child("Policy"), ids.dead_letter_queue_policy)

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
        """Read the consumer queue with the function: an event source mapping and the narrowest grants.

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
        mapping = function.add_event_source_mapping(
            f"{consumer_name}Mapping",
            event_source_arn=queue.queue_arn,
            batch_size=spec.batch_size,
            report_batch_item_failures=spec.report_batch_item_failures or None,
            max_concurrency=spec.max_concurrency,
        )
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
