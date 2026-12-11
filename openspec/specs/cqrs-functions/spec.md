# cqrs-functions Specification

## Purpose

Create the command and query Lambda functions of a feature with declared table access and a minimal role, keeping product specific grants in the product through a hook.

## Requirements

### Requirement: One function per command and per query
The package SHALL create one command function and one query function for every feature that declares them, and none for one that does not.

#### Scenario: Feature with both
- **WHEN** a feature declares a command and a query
- **THEN** two functions exist

#### Scenario: Feature with a query only
- **WHEN** a feature declares only a query
- **THEN** one function exists

### Requirement: The hook is called once per function
The package SHALL call the product hook exactly once for each function it creates, with the site and the function.

#### Scenario: Hook count
- **WHEN** three features with commands and queries are built
- **THEN** the hook is called six times with six distinct sites

### Requirement: The default role is minimal
A function role built with no hook SHALL hold only the permissions to write its logs, to write trace segments while tracing is on, and to read the tables it declares.

#### Scenario: No hook
- **WHEN** a function is built with no hook and one declared table
- **THEN** its policy lists only log writes, trace writes while tracing is on, and read actions on that table, and no write action on any table

### Requirement: Only a command may write
A table declaration with write access SHALL be accepted for a command and SHALL raise for a query.

#### Scenario: Query declares write
- **WHEN** a query declares write access to a table
- **THEN** construction raises and names the feature

### Requirement: A duplicate feature raises
Two features with the same domain and name SHALL raise at synth.

#### Scenario: Duplicate
- **WHEN** two features share domain and name
- **THEN** construction raises and names them

### Requirement: Logical ids are stable
The logical ids of the functions SHALL come from parameters.

#### Scenario: Adopter ids
- **WHEN** the package is built with ids taken from a product fixture
- **THEN** the synthesised ids equal the fixture's
