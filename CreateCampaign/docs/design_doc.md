# Design Document

## Overview
This Lambda implements a “Create Campaign” endpoint that validates input, writes a per-campaign folder and config.json to S3, and optionally provisions a one-time EventBridge Scheduler schedule to invoke an EmailConsumer Lambda at a specific timestamp.
The schedule uses at(yyyy-mm-ddThh:mm:ss) with FlexibleTimeWindow OFF, and provides a RoleArn and Input payload to invoke the consumer Lambda at the requested time.

## Architecture
- Ingress: Synchronous HTTP path (e.g., API Gateway) invokes the function and provides the request body.
- Storage: S3 bucket email-campaign-bucket stores {campaign_id}/config.json and an optional zero-byte “directory” key {campaign_id}/ for console readability.
- Scheduling: EventBridge Scheduler create_schedule creates a one-time at(...) schedule targeting the EmailConsumer Lambda with RoleArn and JSON Input.

## Data Model
- config.json fields: campaign_id, campaign_name, created_at, subject, sender_email, description, campaign_template, schedule_time, tags, status, folder_path, scheduled_execution, and optional schedule_arn and scheduled_timestamp.
- Tags are an array of strings; validation enforces types while leaving semantics to downstream processing.

## Validation
- Required fields: campaign_name, createdAt, subject, sender_email, campaign_template, schedule_time; missing fields produce 400.
- Email format: simple regex check for basic structure before deeper validation by downstream services if any.
- campaign_template: restricted to an allowed set to constrain templates to expected flows. [web:32]
- schedule_time: supports "now" or ISO‑8601 timestamps, accepting Z or +00:00 for UTC and requiring strictly future times.

## Scheduling Details
- Use Scheduler’s at(yyyy-mm-ddThh:mm:ss) for one-time execution and disable FlexibleTimeWindow to reduce delivery jitter.
- Provide Target with Arn for the consumer Lambda, RoleArn for invocation permissions, and JSON Input as the event payload.

## IAM and Security
- The Scheduler execution role (RoleArn) must allow lambda:InvokeFunction on the consumer Lambda and be assumable by the Scheduler service.
- The Lambda’s AWS credentials must have permission to call scheduler:create_schedule and to write S3 objects with the desired content types.

## Error Handling and Retries
- The creation path is synchronous; API Gateway does not auto-retry failed responses, so the function returns precise 4xx/5xx codes with messages.
- Downstream consumer retries are governed by its own trigger semantics, which are out of scope for the creation endpoint.

## Observability
- Emit structured logs for validation failures, S3 writes, and schedule creation results to support troubleshooting.
- Include campaign_id and schedule_name in log lines to aid correlation across services.

## S3 Behavior and Content Types
- Store config.json with ContentType application/json and optionally write a marker “folder” key with application/x-directory for console UX.
- Remember S3 keyspace is flat; directory semantics are a convention presented by the console.

## Time and Format Handling
- Parse ISO‑8601 timestamps with datetime.fromisoformat, normalizing a trailing Z to +00:00 for UTC compatibility when necessary.
- Emit scheduled_timestamp as ISO‑8601 with timezone so consumers can reason about exact timing.

## Limitations and Future Work
- No transactional guarantees around multi-object writes in S3 beyond eventual consistency patterns.
- Consider adding idempotency keys or conditional writes if duplicate campaign_id creation becomes common.