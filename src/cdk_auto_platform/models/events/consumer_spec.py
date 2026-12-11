from dataclasses import dataclass, field
from typing import Optional

from aws_cdk import Duration
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns

# Standard queue limits, read on 2026-12-10 (docs/domain-events.md lists the sources).
MIN_RETENTION_SECONDS = 60
MAX_RETENTION_SECONDS = 14 * 24 * 3600
MAX_VISIBILITY_SECONDS = 12 * 3600
MAX_BATCH_SIZE = 10
MAX_BATCHING_WINDOW_SECONDS = 300
DEFAULT_RETENTION = Duration.days(4)
DEFAULT_DEAD_LETTER_RETENTION = Duration.days(14)


def is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def require_int(value: object, field_name: str, low: int, high: Optional[int] = None) -> None:
    bound = f"at least {low}" if high is None else f"between {low} and {high}"
    if not is_int(value) or value < low or (high is not None and value > high):
        raise ValueError(f"{field_name} must be an integer {bound}, got {value!r}.")


def require_seconds(value: Duration, field_name: str, low: int, high: int) -> int:
    seconds = int(value.to_seconds())
    if not low <= seconds <= high:
        raise ValueError(f"{field_name} must be between {low} and {high} seconds, got {seconds}.")
    return seconds


def _event_types(consumer: str, event_types: object) -> None:
    if not isinstance(event_types, (tuple, list)) or not event_types:
        raise ValueError(f"event_types of consumer '{consumer}' must be a non empty list of strings.")
    if any(not isinstance(e, str) or not e.strip() for e in event_types):
        raise ValueError(f"event_types of consumer '{consumer}' must be non blank strings, got {list(event_types)}.")
    if len(set(event_types)) != len(event_types):
        raise ValueError(f"event_types of consumer '{consumer}' repeats a type: {list(event_types)}.")


@dataclass(frozen=True)
class ConsumerIds:
    """Logical ids an adopter keeps. None leaves the id the construct tree derives."""

    queue: Optional[str] = None
    dead_letter_queue: Optional[str] = None
    subscription: Optional[str] = None
    queue_policy: Optional[str] = None
    dead_letter_queue_policy: Optional[str] = None
    event_source_mapping: Optional[str] = None
    alarm: Optional[str] = None


@dataclass(frozen=True)
class ConsumerConstructIds:
    """Construct ids an adopter keeps, as ``ConsumerIds`` keeps logical ids. None leaves the 2.5.0 id.

    The defaults are ``{name}Queue``, ``{name}DeadLetterQueue``, ``Subscription`` (a child of the queue) and
    ``{name}Mapping`` (a child of the function). A construct id is part of the path a logical id derives from, so each
    one needs the matching logical id pinned in ``ConsumerIds``; ``ConsumerSpec`` refuses to build otherwise.
    """

    queue: Optional[str] = None
    dead_letter_queue: Optional[str] = None
    subscription: Optional[str] = None
    event_source_mapping: Optional[str] = None


def check_construct_id(field_name: str, value: object) -> None:
    """A stated construct id is a non blank string without ``/`` (the path separator) and without edge blanks."""
    if not isinstance(value, str) or not value.strip() or "/" in value or value != value.strip():
        raise ValueError(
            f"{field_name} must be a non blank string with no '/' and no leading or trailing blank "
            f"(it is one level of the construct path), got {value!r}."
        )


# Each stated construct id and the logical ids that would change with it (they derive from the construct path).
_PINS_FOR = {
    "queue": ("queue", "queue_policy", "subscription"),  # the subscription is a child of the queue
    "dead_letter_queue": ("dead_letter_queue",),
    "subscription": ("subscription",),
    "event_source_mapping": ("event_source_mapping",),
}


def _construct_ids(consumer: str, construct_ids: object, ids: "ConsumerIds") -> None:
    if not isinstance(construct_ids, ConsumerConstructIds):
        raise ValueError(f"construct_ids of consumer '{consumer}' must be a ConsumerConstructIds, got {construct_ids!r}.")
    for stated, pins in _PINS_FOR.items():
        value = getattr(construct_ids, stated)
        if value is None:
            continue
        check_construct_id(f"construct_ids.{stated} of consumer '{consumer}'", value)
        missing = [f"ids.{pin}" for pin in pins if not getattr(ids, pin)]
        if missing:
            raise ValueError(
                f"construct_ids.{stated}={value!r} of consumer '{consumer}' changes the logical id derived from the "
                f"construct path, so pin {', '.join(missing)} to the deployed value: a replaced queue loses its messages."
            )


@dataclass(frozen=True)
class DeadLetterAlarmSpec:
    """Opt in alarm on the depth of every dead letter queue. Any message there is a failure worth a look."""

    threshold: int = 1
    evaluation_periods: int = 1
    period: Duration = field(default_factory=lambda: Duration.minutes(5))
    alarm_topic: Optional[sns.ITopic] = None

    def __post_init__(self):
        require_int(self.threshold, "threshold", 1)
        require_int(self.evaluation_periods, "evaluation_periods", 1)


@dataclass(frozen=True, eq=False)
class ConsumerSpec:
    """One consumer: its queue, dead letter queue, filter and, optionally, the function that reads it.

    max_receive_count, batch_size and visibility_timeout have no default: each decides how failures retry and
    how much work one invocation takes, and that is the consumer's contract.

    max_batching_window is the number of seconds (0 to 300) Lambda gathers records before it invokes; None leaves
    the setting out of the template.

    construct_ids states the construct ids of a deployed layout (see ConsumerConstructIds); each needs its logical
    id in ids.
    """

    name: str
    event_types: tuple[str, ...]
    max_receive_count: int
    batch_size: int
    visibility_timeout: Duration
    retention: Duration = DEFAULT_RETENTION
    dead_letter_retention: Duration = DEFAULT_DEAD_LETTER_RETENTION
    queue_name: Optional[str] = None
    dead_letter_queue_name: Optional[str] = None
    encryption_key: Optional[kms.IKey] = None
    function: Optional[lambda_.IFunction] = None
    report_batch_item_failures: bool = False
    max_concurrency: Optional[int] = None
    raw_message_delivery: bool = False
    max_batching_window: Optional[int] = None
    ids: ConsumerIds = field(default_factory=ConsumerIds)
    construct_ids: ConsumerConstructIds = field(default_factory=ConsumerConstructIds)

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("A consumer needs a non blank name.")
        _event_types(self.name, self.event_types)
        require_int(self.max_receive_count, "max_receive_count", 1)
        require_int(self.batch_size, "batch_size", 1, MAX_BATCH_SIZE)
        require_seconds(self.visibility_timeout, "visibility_timeout", 1, MAX_VISIBILITY_SECONDS)
        retention = require_seconds(self.retention, "retention", MIN_RETENTION_SECONDS, MAX_RETENTION_SECONDS)
        dead = require_seconds(
            self.dead_letter_retention, "dead_letter_retention", MIN_RETENTION_SECONDS, MAX_RETENTION_SECONDS
        )
        if dead < retention:
            raise ValueError(
                f"dead_letter_retention ({dead} s) must be at least retention ({retention} s): the clock of a "
                "message keeps running from its first send, so a shorter dead letter queue expires it on arrival."
            )
        if self.max_concurrency is not None:
            require_int(self.max_concurrency, "max_concurrency", 2, 1000)
        if self.max_batching_window is not None:
            require_int(self.max_batching_window, "max_batching_window", 0, MAX_BATCHING_WINDOW_SECONDS)
        _construct_ids(self.name, self.construct_ids, self.ids)
