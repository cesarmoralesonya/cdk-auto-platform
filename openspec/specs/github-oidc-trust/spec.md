# github-oidc-trust Specification

## Purpose

Make the GitHub OIDC role trust only the listed repositories and environments, so the safe trust shape is the only shape and an empty list never widens it.

## Requirements

### Requirement: The trust names the repositories
The trust policy SHALL condition on the audience and on the subject of each listed repository.

#### Scenario: Scoped trust
- **WHEN** a construct built with `repositories=["acme/app"]`
- **THEN** the synthesised trust has `aud` equal to `sts.amazonaws.com` and `sub` like `repo:acme/app:*`

#### Scenario: Environment scoped
- **WHEN** `environments=["prod"]` is also given
- **THEN** the `sub` condition is `repo:acme/app:environment:prod` and no broader pattern remains

### Requirement: A missing or unsafe list fails closed
The construct SHALL raise at synth, with the reason and the migration, when `repositories` is absent, empty, contains `*`, or an entry is not `owner/repo`.

#### Scenario: Absent list
- **WHEN** a construct built as in version 1
- **THEN** synth raises and the message shows the new call

#### Scenario: Wildcard
- **WHEN** `repositories=["acme/*"]`
- **THEN** synth raises and says wildcards are refused

### Requirement: Logical ids are stable
The provider, role and policy logical ids SHALL not change.

#### Scenario: Snapshot
- **WHEN** the version 1 and version 2 templates for the same repository
- **THEN** the resource logical ids are identical; only the trust document differs
