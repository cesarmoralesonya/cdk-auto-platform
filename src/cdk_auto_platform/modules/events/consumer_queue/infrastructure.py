from typing import Optional

from aws_cdk import aws_kms as kms
from aws_cdk import aws_sqs as sqs
from constructs import Construct

from cdk_auto_platform.models.events.consumer_spec import ConsumerSpec
from cdk_auto_platform.models.modules.pug_module import PugModule


class ConsumerQueueParams:
    """What the pug needs: the consumer, and the key resolved by the caller (its own, else the package default)."""

    def __init__(
        self,
        spec: ConsumerSpec,
        encryption_key: Optional[kms.IKey] = None,
        tls_only_policies: bool = True,
        sqs_managed_encryption: bool = True,
    ) -> None:
        self.spec = spec
        self.encryption_key = encryption_key
        self.tls_only_policies = tls_only_policies
        self.sqs_managed_encryption = sqs_managed_encryption


def _encryption(key: Optional[kms.IKey], managed: bool) -> dict:
    """The managed SQS key unless a key is given (or the adopter waived it). Both queues use the same choice."""
    if key is None:
        return {"encryption": sqs.QueueEncryption.SQS_MANAGED if managed else sqs.QueueEncryption.UNENCRYPTED}
    return {"encryption": sqs.QueueEncryption.KMS, "encryption_master_key": key}


def _override(queue: sqs.Queue, logical_id: Optional[str]) -> None:
    if logical_id:
        queue.node.default_child.override_logical_id(logical_id)


class ConsumerQueuePug(PugModule[sqs.Queue]):
    """A consumer queue and its dead letter queue: encrypted, TLS only, with a bounded redrive."""

    def __init__(self, scope: Construct, params: ConsumerQueueParams) -> None:
        spec = params.spec
        crypto = _encryption(params.encryption_key, params.sqs_managed_encryption)
        dead = sqs.Queue(
            scope,
            spec.construct_ids.dead_letter_queue or f"{spec.name}DeadLetterQueue",
            queue_name=spec.dead_letter_queue_name,
            retention_period=spec.dead_letter_retention,
            enforce_ssl=params.tls_only_policies,
            **crypto,
        )
        queue = sqs.Queue(
            scope,
            spec.construct_ids.queue or f"{spec.name}Queue",
            queue_name=spec.queue_name,
            retention_period=spec.retention,
            visibility_timeout=spec.visibility_timeout,
            dead_letter_queue=sqs.DeadLetterQueue(queue=dead, max_receive_count=spec.max_receive_count),
            enforce_ssl=params.tls_only_policies,
            **crypto,
        )
        if params.encryption_key is None and not params.sqs_managed_encryption:
            # CDK writes SqsManagedSseEnabled: false for an unencrypted queue; a deployment without it has no property.
            for created in (dead, queue):
                created.node.default_child.add_property_deletion_override("SqsManagedSseEnabled")
        _override(dead, spec.ids.dead_letter_queue)
        _override(queue, spec.ids.queue)
        self.dead_letter_queue = dead
        super().__init__(queue)
