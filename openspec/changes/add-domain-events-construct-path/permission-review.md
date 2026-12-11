# Permission review: add-domain-events-construct-path

Verdict: BLOCK
Base: origin/main
Reviewed tree: adfe925aa1a1637c18bac7d249b1e5bed8528945956bf856006d013490678e8f
Lens: permission
Reviewer: permission-reviewer, read only, no cloud API called
Re-checked: 2026-12-11 at HEAD 021a496, against the tree above (previous binding e5028ddf...). The diff since the first review is a line length fix in `domain_events.py` and docs wording; no grant, resource, condition or exposure changed, and the conclusions below hold.

The code is acceptable. The verdict stays BLOCK only while the owner's simulation against the real roles has not been
recorded in the result table below (see "Not verified"). No simulation has been recorded yet. It turns PASS when a person
runs the commands below and records the decisions here.

## Grants and exposures this diff adds or widens

| Item | Where | Effect |
| --- | --- | --- |
| `poller_grant="cdk_consume_messages"` (opt in) | `src/cdk_auto_platform/packages/domain_events/domain_events.py`, `connect` | The function role gets the five actions of `queue.grant_consume_messages` on the one consumer queue ARN: ReceiveMessage, DeleteMessage, GetQueueAttributes plus ChangeMessageVisibility and GetQueueUrl. |
| `poller_grant="narrow"` (default) | same | Unchanged: `_CONSUME_ACTIONS` (three actions) plus `kms:Decrypt` family only when the queue has a key. |
| `construct_path`, `topic_construct_id`, `construct_ids` | `domain_events.py`, `consumer_spec.py`, `consumer_queue/infrastructure.py` | Construct ids and `aws:cdk:path` metadata only. No policy, principal, resource or condition is added. |

No new public route, bucket, queue, topic, function URL, resource policy or role is introduced.

## Findings

### Blocking

1. Grant not verified against the real role. The widened value exists only as a unit test over a synthesised template
   (`tests/domain_events/test_construct_path.py:392-450`). Nothing has asked IAM about the target environment's role.
   Per `iam-grant-verification` it is not verified until the commands below are run against the deployed role of each
   target environment (dev and prod), and the result recorded in this file.

### Should fix

1. Owner decision: now written. `docs/domain-events.md:111-113` records that the owner reopened E7 on 2026-12-11 and
   chose option A (`poller_grant="cdk_consume_messages"`), with the reason (the adopter's 16 role policies per stack
   already carry the two extra actions) and the default kept `narrow`. Remaining gap: it names no product and is not
   copied into the verdict's Accepted risks with the owner's name; add that line there so the acceptance sits where an
   auditor looks. This does not replace the simulation.
2. Removal condition: addressed. `docs/domain-events.md:122-125` says the aid is removed in the product's own hardening
   pull request that sets `narrow` again, once the adoption is deployed and the diff is clean, and why the library keeps
   the option. Resolved.

### Note

1. Default stays narrow: `poller_grant` defaults to `NARROW` in the constructor; unknown values raise `ValueError`
   naming both allowed values (`_coerce`, tests at `test_construct_path.py:459`). Fail closed, PASS.
2. Resource scope: `grant_consume_messages(function)` is called on the consumer `queue` only, so the resource is that
   one queue ARN. The dead letter queue is never passed to a grant under either value; test
   `test_no_value_reaches_the_dead_letter_queue` asserts it. Poller access to the DLQ is not widened. PASS.
3. KMS: both branches yield one decrypt statement on the queue's key (`grant_consume_messages` calls the key's
   `grant_decrypt` itself, as the inline comment says; the narrow branch calls it explicitly). Test
   `test_a_key_has_exactly_one_decrypt_statement_under_either_value` asserts the count is 1 for both. No key policy
   change, no new key, no `kms:GenerateDataKey` or `Encrypt` for the consumer. PASS.
4. `construct_path` and the construct id options change `Metadata.aws:cdk:path` and logical ids only (guarded by
   required pins in `_construct_ids` and `_validate_construct_ids`, and a collision validation). They add no IAM
   statements. The snapshot test `test_the_default_grant_snapshot_is_untouched` pins the default templates to 2.5.0.
   Caveat: a changed construct id changes a logical id, which can replace a queue and lose messages; the code refuses
   to build without the matching pin, which is the right control. This is a data safety point, not an IAM one.
5. Wildcards: none added. Resources are exact ARNs from the CDK reference to the queue.
6. Conditions: none apply to these SQS actions; the confused deputy risk does not arise because the principal is the
   function role and the resource is its own queue. TLS-only deny statements are untouched by this diff.
7. Function limits (timeout, memory, concurrency, tracing, alarm): this diff creates no new function. The DLQ depth
   alarm is unchanged. N/A.

Checklist section 9: grants narrow and default narrow PASS; wildcard none PASS; public exposure none PASS; verified
against real role NOT YET; new functions N/A.

## Simulation commands (a person runs them)

Run once per target environment (dev, then prod), using the role the consuming function actually runs as, not the
deploy role and not the account you happen to be logged into. Fill the placeholders.

```bash
ROLE=arn:aws:iam::<account>:role/<function-execution-role-of-the-target-environment>
Q=arn:aws:sqs:<region>:<account>:<consumer-queue-name>
DLQ=arn:aws:sqs:<region>:<account>:<consumer-dead-letter-queue-name>
```

### A. Product on the default value (`narrow`)

```bash
# 1. exactly the three granted actions on the queue: expect allowed x3
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ReceiveMessage sqs:DeleteMessage sqs:GetQueueAttributes \
  --resource-arns "$Q" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text

# 2. the two extra actions the wide value would add, and one write: expect implicitDeny x3
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ChangeMessageVisibility sqs:GetQueueUrl sqs:SendMessage \
  --resource-arns "$Q" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text

# 3. the dead letter queue, any action: expect implicitDeny x4
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ReceiveMessage sqs:DeleteMessage sqs:GetQueueAttributes sqs:ChangeMessageVisibility \
  --resource-arns "$DLQ" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text
```

### B. Product that opted in (`cdk_consume_messages`)

```bash
# 1. exactly the five granted actions on the queue: expect allowed x5
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ReceiveMessage sqs:DeleteMessage sqs:GetQueueAttributes sqs:ChangeMessageVisibility sqs:GetQueueUrl \
  --resource-arns "$Q" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text

# 2. one more than the five (write, purge, tag, delete queue): expect implicitDeny x4
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:SendMessage sqs:PurgeQueue sqs:DeleteQueue sqs:SetQueueAttributes \
  --resource-arns "$Q" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text

# 3. none on the dead letter queue: expect implicitDeny x5
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names sqs:ReceiveMessage sqs:DeleteMessage sqs:GetQueueAttributes sqs:ChangeMessageVisibility sqs:GetQueueUrl \
  --resource-arns "$DLQ" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text
```

### C. Key (only when the queue has a customer managed key)

```bash
KEY=arn:aws:kms:<region>:<account>:key/<key-id>
# expect allowed
aws iam simulate-principal-policy --policy-source-arn "$ROLE" --action-names kms:Decrypt \
  --resource-arns "$KEY" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text
# expect implicitDeny (the poller must not encrypt or mint data keys)
aws iam simulate-principal-policy --policy-source-arn "$ROLE" \
  --action-names kms:Encrypt kms:GenerateDataKey kms:ScheduleKeyDeletion \
  --resource-arns "$KEY" --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output text
```

Context entries: none of these grants carries a condition, so none are needed. If a permission boundary or a
condition is later added to the role, rerun with the keys it names (the simulator supplies no service context).
Row "no attribute context at all" of the three-decision table does not apply here because there is no condition.

Expected decisions in one line: exact actions allowed, one more denied, DLQ denied, nothing outside the one queue
and its key allowed. Record role, date and the actual decisions below.

## Not verified

- No simulation was run (no cloud API call is permitted to this review). Needs a person with
  `iam:SimulatePrincipalPolicy` on the dev and prod function roles.
- Organisation service control policies are not always included by the simulator; a surprise allowed or denied in the
  real call should be checked there.
- Whether the adopting product's deployed role really matches either value: only the person with the account knows.

## Result record (to fill by the person who runs the commands)

| Environment | Role | Date | Variant | Decisions as expected |
| --- | --- | --- | --- | --- |
| dev | | | | |
| prod | | | | |

## Accepted risks

None recorded in this file. The owner's choice of option A is in `docs/domain-events.md:111`; Should fix item 1 asks for it to be restated here with the product named.

Lens permission: BLOCK
