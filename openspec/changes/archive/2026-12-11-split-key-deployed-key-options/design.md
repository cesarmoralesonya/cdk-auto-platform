## Decisions

- **Options on `SplitKey`, no new construct.** Rejected: a second construct for "adopt a deployed key", because it would
  duplicate the spec allow list and the grant actions, and two copies drift.
- **`logical_id` and `alias_logical_id` override the ids of the key resource and of its alias** (`override_logical_id` on the underlying `CfnKey` and `CfnAlias`). The alias moves with the key, keeping its `AliasName`, so pinning only the key would leave a second change. Rejected:
  making `SplitKey` extend `kms.Key` so the path has no extra segment, because that changes the logical id of every key
  already created with 2.3.0, which is exactly the breaking change this change must not cause. Rejected: leaving the
  override to the adopter, because it is then a hand-written exception to the construct being adopted, repeated by each
  product.
- **`None` omits, the default stays.** `enable_key_rotation` defaults to `False` and `pending_window_days` to 30, as in
  2.3.0; `None` omits the property. Rejected: changing the defaults to "omit", which changes every existing template.
  Rejected: a single `emit_defaults` switch, because a deployed key can need rotation omitted and the window set.
- **`include_public_key` on `grant_verify`, default `True`.** `kms:GetPublicKey` is not a custody risk (the public half is
  public), but a consumer that grants least privilege must be able to say it does not want it. Rejected: dropping the
  action by default, which narrows the grant of every 2.3.0 consumer without them asking. It has no effect on an HMAC
  key, whose verify action is `kms:VerifyMac` only.
- **An id that CloudFormation would reject raises at synth with the reason.** It must be a non-empty string of
  letters and digits. Rejected: passing anything through and letting CloudFormation fail at deploy, which is later and
  further from the cause.
- **Uniqueness of the logical id is the adopter's.** The construct sees only its own subtree; two resources with one id
  in a stack is a synth problem the consumer's template already surfaces. Documented, not detected.

## Log

- 2026-12-10: the adopter's corner case hunt found the alias logical id and a second grant site (eight verify roles) that the first version of this change missed; both are in scope now.
- 2026-12-10: written after `adopt-split-key` in iden-q-tx-platform stopped at its property comparison. The numbers in
  the proposal come from synthesising the consumer's two keys and `SplitKey` side by side with `aws-cdk-lib` 2.235.1 and
  library 2.3.0. The consumer's real stacks were not synthesised with `SplitKey`, and CloudFormation's behaviour for an
  explicit `EnableKeyRotation: false` on an HMAC or ML-DSA key was not verified (no AWS account in that session).

### Closure (housekeeping, 2026-12-11)

- Merge: PR 52, commit `0d93bd2`.
- Release: shipped in `Version updated from 2.3.0 to 2.4.0` (commit `545413f`, 2026-12-10, by the release workflow). Derived from `git log`: the merge is an ancestor of that commit and of no earlier version commit.
- No corner case or security report exists under this folder; none is invented here.
- Not verified, carried from the Log above: CloudFormation's behaviour for an explicit `EnableKeyRotation: false` on an HMAC or ML-DSA key, and the consumer's real stacks synthesised with `SplitKey`. Checked by the owner in the adopter's dev deploy.
- Archived by `close-composable-series-housekeeping`. Every unticked box in `tasks.md` carries its reason and who checks it.
