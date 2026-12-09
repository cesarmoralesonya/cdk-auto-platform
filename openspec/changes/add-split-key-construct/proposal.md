## Why

A symmetric token signing key is also the key that verifies, so reaching it to verify is the ability to mint. KMS separates the actions (`GenerateMac` and `VerifyMac`, or `Sign` and `Verify`) on one key, which lets the minter and the checker hold different grants and keeps the key material out of every runtime. The library has no KMS support. Pattern P5.

## What Changes

- `SplitKey` creates a KMS key of an allowed spec (HMAC or an asymmetric signing spec) with deletion protection by default.
- `grant_sign(grantee)` and `grant_verify(grantee)` attach different actions; a verifier never receives a signing action.
- The key policy delegates to IAM and carries no principal wide grant.
- The key spec list is explicit; an unlisted spec raises.

## Out of scope

- Token minting and verification code (the consumer's, see the auth skills).
- Key rotation of asymmetric and HMAC keys, which KMS does not rotate automatically; documented, not automated here.
- Migrating iden-q or xtellaris to the construct: each product adopts it in its own change after the release.
- Anything specific to one product: names, accounts, secret names and values are parameters, never defaults.

## Consumer risk

Additive and opt in. Cost: $1 per key per month plus per request fees (see the discovery's cost table; the HMAC and post quantum rates were not read live and must be checked first). Contained by documenting the cost and by an explicit spec list.
