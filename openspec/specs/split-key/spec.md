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
