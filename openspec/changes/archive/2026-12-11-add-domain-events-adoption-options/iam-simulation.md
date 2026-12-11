# IAM simulation commands (task 3.4)

Written, not run: no command here was executed against any account. The owner runs them after the library version that
carries this change is deployed. They prove that the options leave the publisher and poller grants as they were.

Replace the variables with the deployed values. `PUBLISHER_ROLE` is any role the adopter granted `sns:Publish` on the
topic. `POLLER_ROLE` is the execution role of the consumer function.

## Publisher grant (written by the adopter, unchanged by the package)

```bash
# Allowed: publish to the topic
aws iam simulate-principal-policy --policy-source-arn "$PUBLISHER_ROLE" \
  --action-names sns:Publish --resource-arns "$TOPIC_ARN" \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table

# Denied: reading the consumer queue
aws iam simulate-principal-policy --policy-source-arn "$PUBLISHER_ROLE" \
  --action-names sqs:ReceiveMessage --resource-arns "$QUEUE_ARN" \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table
```

Expected: the first prints `allowed`; the second prints `implicitDeny`. For a consumerless topic only the first
applies, and `QUEUE_ARN` does not exist.

## Poller grant (decision E7: the narrow set, no option)

```bash
# Allowed: the three actions on the consumer queue
aws iam simulate-principal-policy --policy-source-arn "$POLLER_ROLE" \
  --action-names sqs:ReceiveMessage sqs:DeleteMessage sqs:GetQueueAttributes \
  --resource-arns "$QUEUE_ARN" \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table

# Denied: the two actions the CDK helper would add and the poller never calls
aws iam simulate-principal-policy --policy-source-arn "$POLLER_ROLE" \
  --action-names sqs:ChangeMessageVisibility sqs:GetQueueUrl --resource-arns "$QUEUE_ARN" \
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table
```

Expected: the first prints `allowed` three times; the second prints `implicitDeny` twice.
