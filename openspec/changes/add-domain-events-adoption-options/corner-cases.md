# Corner case report

Result: PASS (tests/domain_events/test_adoption_options.py, 43 tests, plus the 60 existing ones, all green).

| Case | Behaviour | Test |
| --- | --- | --- |
| Empty `consumers` without the option | Still raises, so a list emptied by mistake is caught as in 2.4.0 | `test_an_empty_consumer_list_is_still_refused_unless_the_option_is_set` |
| `allow_no_consumers` not a bool | Raises naming the field | `test_the_no_consumer_option_must_be_a_boolean` |
| Option set and consumers given | Template identical to not setting it | `test_the_option_with_consumers_changes_nothing` |
| Option set, other checks | Blank attribute and duplicate names still raise | `test_the_option_does_not_relax_the_other_checks` |
| `connect` on a consumerless topic | Raises, naming the unknown consumer | `test_connecting_a_function_to_a_consumerless_topic_names_the_unknown_consumer` |
| Consumerless topic with `tls_only_policies=False` | No topic policy at all | `test_the_consumerless_topic_honours_the_tls_flag` |
| Window 0, 1, 300 | Accepted and emitted | `test_the_window_accepts_zero_to_three_hundred_seconds` |
| Window 301, -1, 5.5, "5", True | Raises naming `max_batching_window` | `test_a_window_out_of_range_or_not_an_integer_names_the_field` |
| Window set before the function exists | Kept and applied by a later `connect` | `test_a_window_without_a_function_is_kept_for_connect_later` |
| Blank, whitespace or non string `display_name` | Raises naming the field | `test_a_blank_or_non_string_display_name_is_refused` |
| Flags not bool (None, 0, "false") | Raises naming the flag; a truthy string must not silently keep hardening off or on | `test_the_flags_must_be_booleans` |
| Encryption flag false with a KMS key | The key still encrypts; the flag only removes the managed fallback | `test_a_given_kms_key_still_encrypts_when_the_managed_encryption_flag_is_false` |
| Encryption flag false | `SqsManagedSseEnabled` is absent, not `false` (CDK writes `false`; a property deletion override removes it) | `test_both_flags_false_removes_every_policy_that_only_hardening_adds` |
| `ids.dead_letter_queue_policy` with `tls_only_policies=False` | That policy does not exist; raises naming the field instead of ignoring the id silently | `test_a_dead_letter_policy_id_without_a_dead_letter_policy_is_refused_naming_the_field` |
| Each flag alone | The other hardening stays on | `test_tls_flag_alone_keeps_encryption`, `test_encryption_flag_alone_keeps_the_tls_only_policies` |
| Several consumers | Each subscription depends on its own queue policy only | `test_each_subscription_depends_on_its_own_queue_policy_only` |
| Dependency with hardening waived | Still present (it is unconditional) | `test_the_dependency_also_exists_when_hardening_is_waived` |
| Default output | Equals the 2.4.0 baseline file apart from the two subscription `DependsOn` lines | `test_the_default_template_equals_2_4_0_apart_from_the_subscription_dependency`, `test_the_pinned_snapshot_differs_from_the_2_4_0_baseline_only_by_the_subscription_dependency` |
| Poller grant (E7) | Exactly ReceiveMessage, DeleteMessage, GetQueueAttributes with or without the options | `test_the_poller_grant_is_receive_delete_and_attributes_only` |

## Points where the spec needed a reading

1. The requirement "SHALL still grant its publishers" and the scenario "the publisher grant exists" cannot be built as
   written: the package has never granted publish (docs and `test_nothing_grants_publish_to_the_topic`), and the
   proposal says the publisher grant is unchanged. The build keeps it unchanged: a consumerless topic grants nothing
   and the adopter grants publish as before. Tested by `test_a_topic_with_no_consumer_still_grants_nothing_to_publish_and_keeps_the_tls_policy`.
   The wording of the requirement should be corrected by the owner.
2. "SHALL accept a topic declaration with zero consumers" is built as the opt in `allow_no_consumers` and not as a
   loosened check, because defaults must equal 2.4.0 and 2.4.0 raises on an empty list. The scenario holds with the
   option set.

## Not covered

Nothing was deployed. Template level checks only; CloudFormation behaviour of the added `DependsOn` (no replacement)
is the documented expectation and is proved by the `Infra Diff` of the first consumer pin bump (decision E9).
