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

### Requirement: The default construct path is the 2.4.0 one
`SplitKey` SHALL, without `construct_path` or with `"nested"`, synthesise exactly the template 2.4.0 produced, including `Metadata.aws:cdk:path`.

#### Scenario: Default equals 2.4.0
- **WHEN** a `SplitKey` is created without `construct_path` in a stack with path metadata enabled
- **THEN** the template equals the pinned 2.4.0 one, with the key at `<id>/Key/Resource` and the alias at `<id>/Key/Alias/Resource`

#### Scenario: Nested named explicitly
- **WHEN** a `SplitKey` is created with `construct_path="nested"`
- **THEN** its template equals the one of the same `SplitKey` without the argument

### Requirement: The hand built construct path can be restored
`SplitKey` SHALL accept `construct_path="hand_built"` and report the key under `<id>/Resource` and the alias under `<id>/Alias/Resource`.

#### Scenario: Option restores both paths
- **WHEN** a `SplitKey` with an alias is created with `construct_path="hand_built"` in a stack with path metadata enabled
- **THEN** the key resource has `aws:cdk:path` `<stack>/<id>/Resource` and the alias resource has `<stack>/<id>/Alias/Resource`

#### Scenario: No path metadata, none added
- **WHEN** the same `SplitKey` is created in a stack without path metadata
- **THEN** the template equals the one without the option and carries no `Metadata`

### Requirement: The option never changes a logical id or a grant
`construct_path` SHALL NOT change any logical id, any resource property, or any grant.

#### Scenario: Logical ids unchanged with and without the option
- **WHEN** the same `SplitKey` is created with and without `construct_path="hand_built"`, with and without `logical_id` and `alias_logical_id`
- **THEN** the set of logical ids is identical in each pair

#### Scenario: Only the path metadata differs
- **WHEN** the two templates are compared after removing `Metadata`
- **THEN** they are equal

#### Scenario: Grants unchanged
- **WHEN** `grant_sign`, `grant_verify` and `grant_verify(include_public_key=False)` are called with and without the option
- **THEN** every IAM policy is identical, and the narrow verify role has `kms:Verify` and no `kms:GetPublicKey`

### Requirement: An unknown or colliding path configuration fails at synth
`SplitKey` SHALL refuse an unknown `construct_path`, and a `"hand_built"` path already owned by another construct, saying what to do.

#### Scenario: Unknown value refused
- **WHEN** `construct_path` is any value other than `"nested"` or `"hand_built"`, including `None`, an empty string or a non string
- **THEN** construction raises a `ValueError` that names `construct_path` and both accepted values

#### Scenario: Collision refused
- **WHEN** a construct named `Resource`, or `Alias/Resource`, exists inside a `SplitKey` created with `"hand_built"`
- **THEN** synth fails naming the colliding path and saying to rename the child or use `"nested"`

#### Scenario: The same child is accepted by default
- **WHEN** the same children exist inside a `SplitKey` with the default path
- **THEN** synth succeeds and all four paths are distinct

### Requirement: The restored paths equal a hand built key
With `construct_path="hand_built"` and the 2.4.0 options, `SplitKey` SHALL render the same `Metadata` and properties as a hand built `kms.Key` of the same construct id.

#### Scenario: Equality with the reference fixture
- **WHEN** a `SplitKey` (HMAC_256 and ML_DSA_44 fixtures, alias, description, retain, both ids pinned, rotation and pending window `None`) is synthesised next to a `kms.Key` with the same construct id and ids
- **THEN** the two sets of resources, `Metadata` included, are equal

### Requirement: Sign and verify can be granted to one principal as one statement
`SplitKey` SHALL offer `grant_sign_and_verify`, an explicit named grant of exactly the sign and verify actions in one policy statement, and SHALL leave `grant_sign` and `grant_verify` as they are.

#### Scenario: One statement with exactly two actions
- **WHEN** `grant_sign_and_verify(role)` is called on an `ML_DSA_44` key, and on an `HMAC_256` key
- **THEN** the role policy has one statement, scoped to the key ARN, with exactly `kms:Sign` and `kms:Verify` (`kms:GenerateMac` and `kms:VerifyMac` for HMAC), and it equals what the underlying key's `grant` renders for the same actions

#### Scenario: Separate grants unchanged
- **WHEN** `grant_sign`, `grant_verify` and `grant_verify(include_public_key=False)` are called, with and without a `grant_sign_and_verify` for another principal
- **THEN** each of those principals has the statements it had in 2.4.0, and the default template is the 2.4.0 one

#### Scenario: Combined plus separate verify does not widen
- **WHEN** one principal receives `grant_sign_and_verify` and then `grant_verify` (with or without `include_public_key=False`)
- **THEN** its effective actions are exactly the union of what the two calls asked for, and no statement repeats an action

#### Scenario: The public key only when asked
- **WHEN** `grant_sign_and_verify` is called without `include_public_key`, and with `include_public_key=True`
- **THEN** the first has no `kms:GetPublicKey`, and the second has it in the same single statement

#### Scenario: A grant that would exceed Sign and Verify is refused
- **WHEN** `include_public_key` is not a boolean, or is `True` on an HMAC key
- **THEN** a `ValueError` names `include_public_key` and what to do
