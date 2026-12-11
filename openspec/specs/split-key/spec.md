# split-key Specification

## Purpose

Create a KMS key whose signing and verifying actions are granted separately, so the ability to verify never implies the ability to mint.

## Requirements

### Requirement: Verify only grants cannot sign
`grant_verify` SHALL attach only verification actions.

#### Scenario: Verifier
- **WHEN** a role granted verify
- **THEN** its policy has no signing or MAC generation action

#### Scenario: Signer
- **WHEN** a role granted sign
- **THEN** its policy has the signing action and not key administration

### Requirement: The spec is allow listed
A key spec outside the list SHALL raise at synth, listing the valid ones.

#### Scenario: Unlisted
- **WHEN** a symmetric encryption spec
- **THEN** raises and lists the valid specs

### Requirement: Deletion is protected
The key SHALL be retained when the stack is deleted unless the consumer opts in.

#### Scenario: Default
- **WHEN** a key built with defaults
- **THEN** its removal policy is retain

### Requirement: A deployed key keeps its logical ids
`SplitKey` SHALL accept a `logical_id` and an `alias_logical_id` and render the key resource and its alias under exactly those ids.

#### Scenario: The ids are pinned
- **WHEN** a `SplitKey` is created with `logical_id="AccessTokenMacKey2FDD4E35"` and `alias_logical_id="AccessTokenMacKeyAliasC9328771"`
- **THEN** the synthesised template has one KMS key resource with the first id and one KMS alias resource with the second, and the alias keeps its `AliasName`

#### Scenario: An unusable id is refused
- **WHEN** `logical_id` or `alias_logical_id` is empty or contains a character other than a letter or a digit
- **THEN** synth raises a `ValueError` that names the argument and what it accepts

#### Scenario: No id keeps the 2.3.0 ids
- **WHEN** a `SplitKey` is created without either
- **THEN** both logical ids are those 2.3.0 produced for the same scope and construct id

### Requirement: Key properties can be omitted
`SplitKey` SHALL accept `None` for `enable_key_rotation` and `pending_window_days` and omit the property from the template.

#### Scenario: Both omitted
- **WHEN** a `SplitKey` is created with both set to `None`
- **THEN** the key resource has neither `EnableKeyRotation` nor `PendingWindowInDays`

#### Scenario: Defaults unchanged
- **WHEN** a `SplitKey` is created without either argument
- **THEN** the key resource has `EnableKeyRotation: false` and `PendingWindowInDays: 30`, as in 2.3.0

#### Scenario: A window out of range is still refused
- **WHEN** `pending_window_days` is an integer outside 7 to 30
- **THEN** synth raises a `ValueError`

### Requirement: Verify can exclude the public key
`grant_verify` SHALL accept `include_public_key`, and `False` SHALL grant `kms:Verify` without `kms:GetPublicKey` on an asymmetric key.

#### Scenario: Verify only
- **WHEN** `grant_verify(role, include_public_key=False)` is called on an `ML_DSA_44` key
- **THEN** the role policy contains `kms:Verify` for the key and no `kms:GetPublicKey`

#### Scenario: Default grant unchanged
- **WHEN** `grant_verify(role)` is called on an `ML_DSA_44` key
- **THEN** the role policy contains `kms:Verify` and `kms:GetPublicKey`, as in 2.3.0

#### Scenario: A MAC key is unaffected
- **WHEN** `grant_verify` is called on an `HMAC_256` key with either value
- **THEN** the role policy contains `kms:VerifyMac` and nothing else for the key

### Requirement: A deployed key can be reproduced exactly
With the options above set, `SplitKey` SHALL render the same key resource as a hand-built `kms.Key` with the same spec, usage, alias, description and removal policy.

#### Scenario: No difference from the hand-built key
- **WHEN** a `SplitKey` with `logical_id`, `alias_logical_id`, `enable_key_rotation=None` and `pending_window_days=None` is synthesised next to a `kms.Key` of the same spec, alias, description and removal policy under that logical id and alias
- **THEN** the two key resources and the two aliases are equal
