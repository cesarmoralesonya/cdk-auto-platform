## ADDED Requirements

### Requirement: The default layout is the 2.6.0 one
`LambdaObservability` SHALL, without `construct_path` or with `"nested"`, synthesise exactly the template 2.6.0 produced, including `Metadata.aws:cdk:path`, whatever other 2.6.0 option is set.

#### Scenario: Default equals 2.6.0
- **WHEN** a `LambdaObservability` with two functions, `alarm_topic` and the default dashboard is synthesised with path metadata enabled and no `construct_path`
- **THEN** the template equals the pinned `lambda_observability_2_6_0_paths.json` golden file, with an alarm at `<stack>/<id>/<function>-Errors/Resource` and the dashboard at `<stack>/<id>/Dashboard/Resource`

#### Scenario: Default named explicitly
- **WHEN** the same fixture passes `construct_path="nested"`, or the `LambdaObservabilityConstructPath.NESTED` enum value
- **THEN** its template equals the one without the argument

#### Scenario: The default carries no new node
- **WHEN** the default fixture is built
- **THEN** it has no aspect and no validation added by this option

### Requirement: The hand built construct path can be restored for the alarms
`LambdaObservability` SHALL accept `construct_path="hand_built"` and report every alarm it owns without the `<id>` level, only where CDK already wrote the path.

#### Scenario: The measured product layout
- **WHEN** a `LambdaObservability` with id `Default`, `construct_path="hand_built"`, `alarm_kinds=["Errors"]` and `alarm_ids={"Errors": "errors"}` monitors the function `jwt-authorizer`, in stack `S` with path metadata enabled
- **THEN** its alarm is at `S/jwt-authorizer-errors/Resource` and its logical id equals the one of the same construct with `construct_path="nested"`

#### Scenario: Equality with a hand built reference
- **WHEN** the fixture of the previous scenario is compared with an alarm of the same metric, threshold, name, description and id created directly in the stack
- **THEN** the two alarms are equal, `Metadata` included

#### Scenario: Any alarm kind and id
- **WHEN** the three kinds are created with default ids and `"hand_built"`
- **THEN** each alarm is at `S/<function>-Errors/Resource`, `S/<function>-Throttles/Resource` and `S/<function>-Duration/Resource`

#### Scenario: A resource added later is rewritten too
- **WHEN** an alarm is created under the construct after construction, with `"hand_built"`
- **THEN** its path also lacks the id of the construct

#### Scenario: No path metadata, none added
- **WHEN** the same fixture is synthesised without path metadata
- **THEN** the template equals the one without the option and carries no `Metadata`

### Requirement: The option covers the default dashboard
With `"hand_built"` and `dashboard=True`, `LambdaObservability` SHALL report the dashboard without the `<id>` level, and with `dashboard=False` there SHALL be nothing to rewrite for it.

#### Scenario: Dashboard path
- **WHEN** the default dashboard is created with `"hand_built"` in stack `S` with path metadata enabled
- **THEN** it is at `S/Dashboard/Resource`, equal to a `cloudwatch.Dashboard(stack, "Dashboard")` of the same widgets

#### Scenario: No dashboard
- **WHEN** `dashboard=False` is combined with `"hand_built"`
- **THEN** the template has no `AWS::CloudWatch::Dashboard` and the alarms are rewritten as before

### Requirement: The option never changes a logical id, a property or an action
`construct_path` SHALL change `Metadata.aws:cdk:path` only. It SHALL work with every other option and refuse none of them.

#### Scenario: Logical ids unchanged
- **WHEN** the same fixture is synthesised with `"nested"` and with `"hand_built"`, with construct id `Default` and with another id
- **THEN** the logical ids of every resource are equal

#### Scenario: Only the path metadata differs
- **WHEN** every resource of the two templates is compared after removing `Metadata`
- **THEN** they are equal, `AlarmActions`, `Tags`, `AlarmName`, `AlarmDescription` and `TreatMissingData` included

#### Scenario: No alarms
- **WHEN** `no_alarms_reason` is given with `"hand_built"` and `dashboard=True`
- **THEN** no alarm exists, the dashboard is rewritten, and the warning and the construct metadata are as without the option

#### Scenario: Nothing owned
- **WHEN** `no_alarms_reason` is given with `"hand_built"` and `dashboard=False`
- **THEN** construction and synth succeed and the template has no resource owned by the construct

#### Scenario: With the other options
- **WHEN** `alarm_kinds`, `alarm_ids`, `alarm_name`, `alarm_description`, `alarm_topic` and `dashboard_name` are set with `"hand_built"`
- **THEN** each keeps the effect it has with `"nested"` and only the path differs

### Requirement: An unknown or colliding path configuration fails closed
`LambdaObservability` SHALL raise at construction for an unknown `construct_path`, and with `"hand_built"` SHALL fail synth when another construct or another instance reports or owns a path it reports.

#### Scenario: Unknown value
- **WHEN** `construct_path` is `"flat"`, `None`, `True` or `3`
- **THEN** construction raises `ValueError` naming the argument and the values `'nested'` and `'hand_built'`, and leaves no child in the tree

#### Scenario: A sibling owns the path
- **WHEN** a `"hand_built"` instance reports `S/Dashboard/Resource` and the stack also holds a `cloudwatch.Dashboard(stack, "Dashboard")`
- **THEN** synth fails naming the path, both owners and the ways out (rename, `dashboard=False`, or `"nested"`)

#### Scenario: A hand built alarm with the same id
- **WHEN** an alarm directly in the stack has the construct id of one the instance reports
- **THEN** synth fails naming the path and both owners

#### Scenario: Two instances reporting one path
- **WHEN** two `"hand_built"` instances in one scope, with ids `Default` and `Extra`, monitor the same function with default alarm ids
- **THEN** synth fails naming both ids and the path

#### Scenario: Two instances with distinct paths
- **WHEN** the second instance has other `alarm_ids` and `dashboard=False`, or monitors other functions
- **THEN** synth succeeds and every path is distinct

#### Scenario: No metadata, no refusal
- **WHEN** a colliding fixture is synthesised without path metadata
- **THEN** synth succeeds, because no path is reported

### Requirement: The behaviour holds on the supported CDK versions
The default template, the `"hand_built"` template and every refusal SHALL be the same on aws-cdk-lib 2.235.1 and 2.278.0.

#### Scenario: Matrix
- **WHEN** the fixture and the whole suite run on both versions
- **THEN** the templates of the fixture are equal and the suite passes on both
