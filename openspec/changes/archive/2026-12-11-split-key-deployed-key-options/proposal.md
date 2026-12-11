## Why

`SplitKey` 2.3.0 cannot take over a KMS key that is already deployed. Measured against the two keys iden-q runs in
production (an `HMAC_256` access token key and an `ML_DSA_44` quota signing key), adopting it gives each key a new
logical id and its alias a new logical id (the key becomes a child named `Key`, so its path gains a segment), adds `EnableKeyRotation: false` and
`PendingWindowInDays: 30` to a template that has neither, and makes `grant_verify` on an asymmetric key add
`kms:GetPublicKey` (in iden-q, for eight verify roles besides the command roles). A new logical id on a KMS key is a replacement: the old key is retained, an empty one is created, and
everything signed by the old key stops verifying. The adopter's own proposal says a replacement is never allowlisted, so
the adoption is stopped until the library can reproduce a deployed key.

## What Changes

- `SplitKey` accepts `logical_id` and `alias_logical_id`, the logical ids of the key resource and of its alias, so an adopter can pin the ids of a deployed key.
- `enable_key_rotation` and `pending_window_days` accept `None`, which omits the property from the template. The
  defaults stay `False` and 30, so a template synthesised without the new arguments is unchanged.
- `grant_verify` accepts `include_public_key`, default `True`. `False` grants `kms:Verify` alone on an asymmetric key.

## Out of scope

- Changing any default. A published version is forever: a default that changes the synthesised output is a breaking
  change for every consumer's stacks, whatever the semver says.
- Rotating or re-keying a key, and anything about a consumer's token format or authorizer.
- Detecting that two resources in one stack carry the same logical id: the library cannot see the consumer's other
  resources, so the adopter owns that, and the design says so.
- Adopting the construct in iden-q or xtellaris: each product does it in its own change after the release and its own
  pin pull request.

## Consumer risk

Additive and opt in: every new argument defaults to the 2.3.0 behaviour, and a test pins the default template. Contained
by that test, by validating `logical_id` (non-empty, alphanumeric, which is what CloudFormation accepts), and by a test
that renders the full set of options against a hand-built `kms.Key` and finds no difference.
