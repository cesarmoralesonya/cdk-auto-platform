## ADDED Requirements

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
