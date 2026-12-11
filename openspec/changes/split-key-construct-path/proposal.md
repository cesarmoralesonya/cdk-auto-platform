## Why

`SplitKey` 2.4.0 reproduces the logical ids of a deployed key and its alias, their properties, the deletion policy, the
absent rotation and pending window, and the grants. The consumer iden-q-tx-platform re-measured `adopt-split-key` against
2.4.0 (pull request iden-q/iden-q-tx-platform#509, 2026-12-11) and its infra diff gate, which has an empty allowlist and
compares synthesised templates, still reports 4 differences per environment. All four are `Metadata.aws:cdk:path`: a
hand built `kms.Key(scope, id)` reports `<id>/Resource` and `<id>/Alias/Resource`, while `SplitKey` nests the key under a
child named `Key` and reports `<id>/Key/Resource` and `<id>/Key/Alias/Resource`. The product wants a template diff of
exactly zero, with no allowlist entry.

A second difference, found by iden-q-tx-platform pull request #508 (owner decision 2026-12-11): the command and query
roles of its subscriptions feature need both `kms:Sign` and `kms:Verify` on one key, and the product has one policy
statement carrying both. `grant_sign` plus `grant_verify` render two statements, which is a template difference on four
roles (dev and prod, command and query). #508 worked around it through the underlying key's `grant`; the library should
cover it so the consumer needs no workaround.

## What Changes

- `SplitKey` accepts `construct_path`, one of `"nested"` (default) and `"hand_built"` (or the `SplitKeyConstructPath`
  enum). `"hand_built"` makes the key report `<id>/Resource` and the alias `<id>/Alias/Resource`.
- An unknown value raises `ValueError` at construction, naming the two accepted values.
- With `"hand_built"`, a construct inside the `SplitKey` that already owns one of the two paths (a child named
  `Resource`, or `Alias/Resource`) makes synth fail, saying to rename it or use `"nested"`.
- New `grant_sign_and_verify(grantee, *, include_public_key=False)` grants the sign and verify halves to one principal as a
  single statement with exactly `kms:Sign` and `kms:Verify` (`kms:GenerateMac` and `kms:VerifyMac` on an HMAC key).
  `include_public_key=True` adds `kms:GetPublicKey` to that same statement; a non boolean value, or `True` on an HMAC
  key, raises `ValueError`.
- `SplitKeyConstructPath` is exported from `cdk_auto_platform.packages.split_key`.

## Out of scope

- Any change to a logical id, a property, an existing grant method or a default. The option rewrites `Metadata.aws:cdk:path` and nothing
  else, so it works with the 2.4.0 `logical_id` and `alias_logical_id` pins and does not replace them.
- Making `SplitKey` extend `kms.Key` or placing the key directly under the caller's scope.
- A normaliser for the consumer's diff gate.
- Version bump and release: the owner serialises releases (tasks 4.1 and 4.2 stay open).
- Adopting the option in iden-q or xtellaris: each product does it in its own change after the release and its pin.

## Consumer risk

Additive and opt in. With the default the synthesised template, path metadata included, is byte for byte the 2.4.0 one
(a test pins it). The combined grant is a new method: `grant_sign` and `grant_verify` render as before, and the
separation of custody stays the default. The risk of the new method is that a principal holds both halves; it is
opt in, named so an auditor can search for `grant_sign_and_verify`, and limited to the two actions. With `"hand_built"` only `Metadata.aws:cdk:path` of the two resources changes; CloudFormation ignores
that metadata, so it is no replacement and no update of a resource. A test compares every resource with and without the
option after removing `Metadata`, another compares logical ids with and without pins, and a third renders the option
next to a hand built `kms.Key` and finds no difference in `Metadata` or properties.
