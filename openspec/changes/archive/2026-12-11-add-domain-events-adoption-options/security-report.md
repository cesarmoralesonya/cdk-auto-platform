# Security report

Result: PASS (template level tests; no deployment, no account access).

| Threat | Finding | Evidence |
| --- | --- | --- |
| An option weakens a consumer silently | Both hardening flags default to true and are strict booleans, so a truthy string or None cannot turn them off by accident. Turning one off is an explicit keyword and shows in the consumer template diff. | `test_the_flags_must_be_booleans`, `test_passing_the_flags_as_true_equals_passing_nothing` |
| Default output regresses | Default template equals 2.4.0 apart from the subscription `DependsOn` | `test_the_default_template_equals_2_4_0_apart_from_the_subscription_dependency` |
| Waiving TLS removes the SNS allow rule or widens it | The queue policy keeps one allow, `sqs:SendMessage` for SNS with `aws:SourceArn` on this topic, with or without the flags | `test_the_queue_policy_still_lets_only_this_topic_send_when_waived` |
| A consumerless topic becomes publishable by anyone | The package adds no allow statement and no publish grant; the only topic policy statements are TLS denials | `test_a_topic_with_no_consumer_still_grants_nothing_to_publish_and_keeps_the_tls_policy` |
| Poller grant widened by an option | No option touches it; it stays the three actions (decision E7), no `sns:` action | `test_the_poller_grant_is_receive_delete_and_attributes_only` |
| A key is bypassed by the encryption flag | A given KMS key always encrypts; the flag only removes the managed fallback | `test_a_given_kms_key_still_encrypts_when_the_managed_encryption_flag_is_false` |
| Display name leaks data | It is a free text label the adopter supplies; the construct only checks it is a non blank string | `test_a_blank_or_non_string_display_name_is_refused` |

Residual risk: with `tls_only_policies=False` plain HTTP requests are no longer denied, and with
`sqs_managed_encryption=False` a queue without a key is unencrypted at rest. Both are documented as a migration aid in
`docs/domain-events.md` and are named for what they turn off.

The IAM simulation commands for the unchanged grants are in `iam-simulation.md` and have not been run.
