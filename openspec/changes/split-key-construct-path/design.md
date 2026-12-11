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

## Log

- 2026-12-11: written from the measurement in iden-q/iden-q-tx-platform#509. The consumer's real stacks were not
  synthesised here; the equality evidence is a hand built `kms.Key` of the same spec, alias, description and ids.
- 2026-12-11: `Template.from_stack` omits `aws:cdk:path` unless the context `aws:cdk:enable-path-metadata` is true; the
  existing 2.4.0 tests never saw the metadata, which is why the path difference was invisible to them. The tests of this
  change set that context. A consumer whose gate reads `cdk synth` output has it on by default.
- 2026-12-11: the path metadata is written when the resource is constructed, so the rewrite happens in `SplitKey.__init__`
  and needs no aspect.
