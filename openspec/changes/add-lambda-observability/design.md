## Context

From the discovery in the marketplace repository (`docs/discovery/iac-capability`), validated at Gate A on 2026-12-09.

## Decisions

### 1. Three alarms per function

Rejected: One composite alarm. A composite costs five times a standard alarm and hides which signal fired.

### 2. Missing data treated as not breaching

Rejected: Treat missing as breaching. A function that is simply not invoked would page.

### 3. Alarms live in a separate stack of the consumer

Rejected: Alarms in the function's stack. 81 alarms would push a function stack toward the 500 resource template limit.

## Threat model

Information disclosure: alarm names and the dashboard show function names, which are not secrets. Denial: alarm actions on a topic the consumer controls. No data plane access is granted by the construct.

## Operations

Observability is the feature. Failure mode: an empty list or duplicate function names raise at synth (ambiguous). Rollback: remove the construct; alarms are deleted by CloudFormation.

## Log

Empty until the work starts; each task writes what it taught that this design did not say.
