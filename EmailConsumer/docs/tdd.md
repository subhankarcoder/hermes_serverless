# TDD Plan

## Unit Tests: Event and Routing
- Returns 400 for missing or malformed Records[0].s3 fields in the event input.
- For scheduled_execution=False and real S3 events containing eventTime, proceeds with processing; for scheduled_execution=False and Scheduler-style events without eventTime, returns a 200 skip message.
- For scheduled_execution=True and Scheduler-style events lacking eventTime, proceeds with processing; for scheduled_execution=True and real S3 events with eventTime, returns a 200 skip message.

## Unit Tests: S3 Access
- Loads {campaign_id}/config.json via s3.get_object and parses JSON, returning 400 on NoSuchKey or invalid JSON.
- Loads HTML by key in the received event and loads the sibling CSV by replacing .html with .csv, returning 400 when CSV is missing.
- On completion, writes updated config.json with s3.put_object and ContentType application/json.

## Unit Tests: Validation and SES
- Validates sender_email format using a regex and returns 400 on mismatch.
- Calls ses.get_identity_verification_attributes and rejects when VerificationStatus is not Success.
- In sandbox-oriented scenarios, ensure tests cover expected failures when recipients are unverified to reflect SES sandbox constraints.

## Unit Tests: Personalization and Sending
- Parses CSV with csv.DictReader to produce row dictionaries and substitutes {{key}} tokens in both HTML and Subject via re.sub.
- Sends each row with ses.send_email using UTF-8 HTML body per SDK shape, increments success_count on success, and captures ClientError per recipient on failure.
- Aggregates up to the first five errors in the response body and reports totals for successful_sends and failed_sends.

## Integration Tests
- End-to-end test: upload HTML and CSV to S3, emit a real S3 ObjectCreated event to Lambda, and assert that SES is called with expected personalized payloads and that config.json is updated.
- Scheduled flow test: invoke Lambda with a Scheduler-style Input simulating an S3 event (without eventTime), assert routing behavior and email sends mirror the immediate flow under scheduled_execution=True.

## IAM and Negative Tests
- Validate that missing ses:SendEmail or ses:GetIdentityVerificationAttributes permissions cause appropriate ClientError handling and 400/500 responses as coded.
- Validate that missing s3:GetObject or s3:PutObject permissions cause appropriate failures and do not partially corrupt config.json.
