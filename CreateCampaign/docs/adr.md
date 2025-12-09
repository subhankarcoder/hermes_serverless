# Architectural Decision Record (ADR)

## Title
Serverless campaign creation with S3 storage and one-time scheduling via EventBridge Scheduler

## Status
Accepted

## Context
The system must accept a JSON payload over a synchronous invocation path, validate inputs, persist campaign metadata, and optionally schedule a one-time execution to trigger a downstream email consumer Lambda at an exact point in time.
Amazon S3 will be used to store campaign configuration as JSON and to provide a logical folder per campaign, acknowledging that S3 presents a flat keyspace and the console may display 0‑byte “folder” marker objects with content type application/x-directory.
One-time scheduling is best represented with EventBridge Scheduler’s at(yyyy-mm-ddThh:mm:ss) expression, which triggers the specified target once at the requested time.
EventBridge Scheduler requires a Target.Arn for the consumer Lambda and a Target.RoleArn execution role that grants lambda:InvokeFunction, and accepts a JSON Input string for the invocation payload.
Datetime parsing relies on Python’s datetime.fromisoformat for ISO‑8601 strings, accommodating UTC as Z or +00:00 in modern Python versions or by normalizing Z to +00:00 when needed.

## Decision
- Persist campaign metadata as config.json under a per-campaign prefix in S3 and write a zero-byte key with a trailing slash to mimic a folder for console ergonomics.
- Validate and parse schedule_time, and when it is future-dated, create an EventBridge Scheduler schedule using an at(...) expression with FlexibleTimeWindow set to OFF to minimize jitter.
- Target the EmailConsumer Lambda with a Scheduler Target object that includes Arn, RoleArn, and a well-formed JSON Input payload modeling the downstream consumer’s expected structure.
- For synchronous invocations (e.g., API Gateway), return a 201 response on success without relying on platform retries, and surface validation failures as 4xx responses.
- Use datetime.fromisoformat with normalization of a trailing Z to +00:00 to correctly parse UTC timestamps, and reject past timestamps.

## Consequences
- Pros: Minimal moving parts, low operational burden, and precise one-time scheduling with a managed target invocation and simple S3-based configuration storage.
- Cons: S3 is not a hierarchical filesystem and “folders” are a console convention, so marker objects are cosmetic and not enforced by the service.
- Security: The Scheduler target requires a RoleArn with least-privilege permissions to invoke the consumer Lambda, which must be managed alongside function updates.
- Reliability: With FlexibleTimeWindow OFF, invocations occur at the requested time; for synchronous creators, retries must be handled at the caller or workflow level if needed.

## Alternatives Considered
- EventBridge rule with cron/rate: Suitable for recurring schedules but less direct for one-time fire-and-forget compared to at(...).
- Step Functions: Adds control over retries/timeouts but increases cost and complexity relative to a single scheduled invoke.
- SQS delay queues: Works for shorter delays but lacks the explicit one-time “run at timestamp” semantics and management features of Scheduler.
- DynamoDB for configuration: Adds transactional semantics but increases complexity over S3 for simple document storage needs.