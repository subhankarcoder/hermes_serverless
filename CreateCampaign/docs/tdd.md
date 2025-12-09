# TDD Plan

## Unit Tests: Validation
- Returns 400 when body is missing or invalid JSON, with an explanatory error message.
- Returns 400 with a list of missing fields when required fields are absent.
- Returns 400 for invalid sender_email that fails a basic regex structure check.
- Returns 400 when campaign_template is not in the allowed set.
- Accepts schedule_time of "now" and sets scheduled_execution to False.
- Parses ISO‑8601 schedule_time correctly, including Z or +00:00 for UTC, and rejects past timestamps.

## Unit Tests: S3 Writes
- If head_object on {campaign_id}/config.json returns 404, proceeds to create the campaign; if not 404, returns 409 conflict.
- Writes a zero-byte key {campaign_id}/ with ContentType application/x-directory for console folder semantics.
- Writes config.json to {campaign_id}/config.json with ContentType application/json and expected fields.

## Unit Tests: Scheduler Creation
- When scheduled_execution is True, calls scheduler.create_schedule with Name=email-campaign-{campaign_id}.
- Uses ScheduleExpression at(yyyy-mm-ddThh:mm:ss) and FlexibleTimeWindow Mode=OFF.
- Supplies Target with consumer Lambda Arn, RoleArn, and a well-formed JSON Input string.
- Captures response.ScheduleArn and rewrites config.json to include schedule_arn.

## Integration Tests: Local and Cloud
- LocalStack-based test spins up S3 and EventBridge Scheduler emulations, creates a schedule, and verifies that the consumer endpoint receives the configured payload at the requested time window.
- Cloud integration test in a sandbox account verifies IAM RoleArn permissions for lambda:InvokeFunction and correct schedule execution.

## Negative and Edge Cases
- schedule_time equal to or earlier than now returns 400 with a clear message.
- Invalid ISO‑8601 strings cause 400 with an instructional error about acceptable formats.
- Missing RoleArn or invalid Arn in the target causes schedule creation failure and a 500 path with logged error context.
- Large tags arrays or non-string entries produce 400 with an index-specific message for the offending tag.

## Observability and Logging Tests
- Logs include campaign_id, schedule_name, and bucket/key on both success and failure paths.
- Validation errors and ClientError exceptions include stack traces or structured fields sufficient for triage.

## Performance and Load
- Multiple concurrent creations with distinct campaign_id values do not conflict and complete within expected latency bounds.
- Optional: Soak test schedule creation to validate handling under many one-time at(...) schedules and ensure no jitter beyond FlexibleTimeWindow OFF behavior.