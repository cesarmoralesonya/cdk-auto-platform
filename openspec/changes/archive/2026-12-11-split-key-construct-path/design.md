## Decisions

- **A named option `construct_path` with two values, `"nested"` (default) and `"hand_built"`.** It is an enum
  (`SplitKeyConstructPath`, also accepted as a string) so the argument says what the path is, and a third layout can be
  added without a second boolean. Rejected: a boolean such as `flat_path=True`, because it cannot say which flat layout,
  cannot grow, and an unknown value would be silently falsy or truthy. Rejected: a free text `path` argument, because it
  would let a caller write any string into the metadata and defeat the diff the option exists to make honest.
- **The option rewrites `Metadata.aws:cdk:path` of the key and the alias, and nothing else.** The construct tree keeps
  its child `Key`, so the logical ids (derived from the tree, not from the metadata) are those of 2.4.0 and the
  `logical_id` and `alias_logical_id` pins keep their meaning. It only rewrites a path CDK already wrote, so with path
  metadata disabled the template has no `Metadata` with or without the option. Rejected: creating the `kms.Key` directly
  under the caller's scope or under the `SplitKey` id, because the `SplitKey` already owns `<id>` in its scope (a second
  construct with that id throws) and because it would change the logical id of every key created with 2.3.0 and 2.4.0.
  Rejected: making `SplitKey` extend `kms.Key`, for the same logical id reason (already rejected in
  `split-key-deployed-key-options`).
- **What it refuses (fail closed).** (1) An unknown or non string `construct_path` raises `ValueError` at construction
  naming `'nested'` and `'hand_built'`. (2) With `"hand_built"`, any construct inside the `SplitKey` whose path equals
  `<id>/Resource` or `<id>/Alias/Resource` makes synth fail with both paths, the offending path, and the two ways out
  (rename the child, or use `"nested"`), because two resources would then report one path and the diff would be
  ambiguous. The check is a construct validation, so a child added after construction is also caught. It does not refuse a
  combination with `logical_id`, `alias_logical_id` or any other argument: the option cannot change a logical id, so no
  combination is unsafe, and refusing `"hand_built"` without pins would block a new key that only wants the tidy path.
  Rejected: warning and continuing on a collision, since nothing reads a warning at synth.
- **The library fixes this, not a normaliser in the consumer's gate.** The gate's empty allowlist is a deliberate
  control: any normalisation rule that drops or rewrites `aws:cdk:path` hides every future path difference for every
  resource, not only these two keys, and each product would write and maintain its own copy. The library knows exactly
  which two paths it moves and why, so it states them once, under test, in one option. Rejected: an allowlist entry per
  environment (4 per environment, grows with every key, and the allowlist is meant to stay empty).
- **The default stays 2.4.0 byte for byte, path metadata included.** A published version is forever; a test builds the
  default template with path metadata on and compares it with the pinned 2.4.0 output.
- **Grants are untouched.** The option runs after the key exists and touches neither `grant_sign` nor `grant_verify`; a
  test compares every policy with and without the option and checks `include_public_key=False` still omits
  `kms:GetPublicKey`.

- **A named method `grant_sign_and_verify`, not a flag on the existing grants.** Both halves in one statement is a
  different custody decision from either grant, so it gets its own name an auditor can search for to list every
  principal holding both. It adds exactly the two actions, nothing else. Rejected: `grant_sign(grantee, also_verify=True)`
  or a `grant_verify` flag, because the existing call sites would then read as single purpose while holding both, and the
  separate grants must stay as they are. Rejected: consumers calling `key.key.grant(...)` themselves (the #508
  workaround), because it bypasses the spec aware action choice (`GenerateMac` against `Sign`) and is invisible to a
  search for the named method.
- **`kms:GetPublicKey` only when asked, and it is refused where it cannot apply.** `include_public_key` defaults to
  `False` (the consumer holds exactly Sign and Verify); `True` adds it to the same single statement. A non boolean value
  and `True` on an HMAC key (no public key) raise `ValueError` saying what to do. Rejected: always including it, which
  would widen the combined grant beyond Sign and Verify, and silently ignoring it on HMAC, which hides a mistaken call.
- **Combined plus a separate `grant_verify` on one principal.** Effective actions are the union of what each call asked
  for: nothing is widened and no statement repeats an action, but the policy carries the verify action in two
  statements. Rejected: tracking grantees inside `SplitKey` to merge or skip the second grant, because it needs identity
  of principals across calls, changes what `grant_verify` renders depending on call order, and the redundancy is
  harmless; a consumer who wants one statement calls only `grant_sign_and_verify`.

## Log

- 2026-12-11: scope extended by the owner (via the orchestrating session) with the combined grant after
  iden-q-tx-platform#508 found the two statement difference on four roles. The change keeps the folder name
  `split-key-construct-path` although it now covers the combined grant as well as the path; renaming would orphan the
  references already made to it.

- 2026-12-11: written from the measurement in iden-q/iden-q-tx-platform#509. The consumer's real stacks were not
  synthesised here; the equality evidence is a hand built `kms.Key` of the same spec, alias, description and ids.
- 2026-12-11: `Template.from_stack` omits `aws:cdk:path` unless the context `aws:cdk:enable-path-metadata` is true; the
  existing 2.4.0 tests never saw the metadata, which is why the path difference was invisible to them. The tests of this
  change set that context. A consumer whose gate reads `cdk synth` output has it on by default.
- 2026-12-11: the path metadata is written when the resource is constructed, so the rewrite happens in `SplitKey.__init__`
  and needs no aspect.

- 2026-12-11, closing: Released in 2.5.0 (tag 2.5.0, PyPI lists 2.5.0, read 2026-12-11). Tasks 4.1 and 4.2 ticked and the change archived; the earlier notes that the release was left to the owner are history, the release has happened.
