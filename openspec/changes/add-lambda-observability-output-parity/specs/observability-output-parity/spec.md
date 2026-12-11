## ADDED Requirements

### Requirement: Defaults keep the 2.5.0 output
A `LambdaObservability` built without `alarm_description`, `dashboard` and `no_alarms_reason` SHALL synthesise the same
template as 2.5.0, and passing each new option at its default value SHALL change nothing.

#### Scenario: Default equality
- **WHEN** a fixture is synthesised with no new option
- **THEN** the template equals the 2.5.0 template, which equals `tests/snapshots/lambda_observability_2_4_0.json` for the same fixture

#### Scenario: Options at their default values
- **WHEN** the same fixture is synthesised with `dashboard=True`, `alarm_description=None` and `no_alarms_reason=None`
- **THEN** the template equals the default template

### Requirement: The alarm description can be supplied
The construct SHALL accept `alarm_description`, a callable taking the function name and the kind and returning the
description of that alarm. It SHALL refuse a value that is not callable, a result that is not a string, a blank result
and a result longer than 1024 characters, and it SHALL resolve every description before any alarm is created.

#### Scenario: Product text
- **WHEN** the callable returns `Errors alarm for tx-prod-auth-commands` for key `tx-prod-auth-commands` and kind `Errors`
- **THEN** that alarm has exactly that `AlarmDescription` and the other alarms keep theirs

#### Scenario: Default text
- **WHEN** no callable is passed
- **THEN** each description is `{kind} for the Lambda function {key}`

#### Scenario: Blank or oversize
- **WHEN** the callable returns a blank string, or a string of 1025 characters
- **THEN** the construct raises naming the function, the kind and the limit, and no alarm exists in the tree

#### Scenario: Not callable
- **WHEN** a string is passed as `alarm_description`
- **THEN** the construct raises and says a callable of function name and kind is required

### Requirement: The dashboard can be left to the product
The construct SHALL accept `dashboard`, a boolean defaulting to `True`. With `False` it SHALL create no dashboard, SHALL
expose `dashboard` as `None`, SHALL refuse `dashboard_name` and SHALL not reserve the construct id `Dashboard` for the
dashboard.

#### Scenario: No dashboard
- **WHEN** `dashboard=False` is passed
- **THEN** the template holds no `AWS::CloudWatch::Dashboard` and the alarms are unchanged

#### Scenario: Contradictory name
- **WHEN** `dashboard=False` and `dashboard_name="x"` are passed
- **THEN** the construct raises and says a name needs a dashboard

#### Scenario: Not a boolean
- **WHEN** `dashboard="no"` is passed
- **THEN** the construct raises and says a boolean is required

#### Scenario: The product dashboard keeps its identity
- **WHEN** the product creates its own dashboard in its stack with construct id `dashboard` next to a `LambdaObservability` with `dashboard=False`
- **THEN** that dashboard has the logical id it has without the construct

### Requirement: No alarms is an explicit, reasoned mode
The construct SHALL create no alarms only when `no_alarms_reason` is a literal, non blank, single line string of at most 200
characters, with no control character. It SHALL print that reason as a warning in the synth output and keep it in the construct metadata. An empty
`alarm_kinds` SHALL keep raising, and the message SHALL name `no_alarms_reason`. The mode SHALL refuse to combine with
`alarm_kinds`, `alarm_ids`, `alarm_name`, `alarm_description` and `alarm_topic`.

#### Scenario: Declared absence
- **WHEN** `no_alarms_reason="dev: zero alarms by design, cost decision of 2026-12"` is passed with two functions
- **THEN** no `AWS::CloudWatch::Alarm` exists, `alarms` maps each function to an empty list and the stack carries a warning annotation holding that text

#### Scenario: Empty kinds still refused
- **WHEN** `alarm_kinds=[]` is passed without a reason
- **THEN** the construct raises, says at least one kind is required and names `no_alarms_reason`

#### Scenario: Blank or token reason
- **WHEN** `no_alarms_reason` is blank, only spaces, 201 characters long or an unresolved token
- **THEN** the construct raises and says what a valid reason is

#### Scenario: Control character
- **WHEN** `no_alarms_reason` holds a newline or another control character
- **THEN** the construct raises and says the reason must be one line of printable characters

#### Scenario: Contradiction
- **WHEN** `no_alarms_reason` is passed together with `alarm_kinds=["Errors"]` or with an `alarm_topic`
- **THEN** the construct raises naming both options

#### Scenario: Functions still checked
- **WHEN** `no_alarms_reason` is passed with an empty function list or two functions named alike
- **THEN** the construct raises as it does without the reason

#### Scenario: Dashboard only dev
- **WHEN** `no_alarms_reason` is passed and `dashboard` is left at its default
- **THEN** the dashboard exists and needs no timeout for any function

### Requirement: Adoption caveats are pinned
The construct id `Default` SHALL add no segment to the logical id of an alarm, and an imported function whose name is
unresolved SHALL be keyed by its construct id. Both are documented and covered by a test, so a later change cannot alter
them silently.

#### Scenario: Default id
- **WHEN** the construct is created with construct id `Default` and an alarm id `tx-auth-errors`
- **THEN** the alarm logical id equals the one of an `Alarm` created directly in the stack with the same id

#### Scenario: Imported by name
- **WHEN** a function is imported with `from_function_name` and construct id `fn-a`
- **THEN** the key used for ids, names and descriptions is `fn-a`

#### Scenario: Imported by literal ARN
- **WHEN** a function is imported with `from_function_arn` and a literal ARN
- **THEN** the alarm dimension `FunctionName` is the literal function name in the template
