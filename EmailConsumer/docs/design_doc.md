# Design Document

## Overview
This Lambda handles email campaigns by ingesting a campaign’s HTML and CSV from S3, rendering per-row placeholders, and sending messages through Amazon SES with basic validation and post-run status updates.
Invocation can come from a genuine S3 event or from EventBridge Scheduler with a simulated S3 event payload, and the code routes only the intended trigger according to campaign_config.scheduled_execution and presence of eventTime.

## Triggers and Routing
- Real S3 notifications include eventTime in the Records[0] structure, while Scheduler-invoked events carry whatever JSON Input the schedule supplies, which may omit eventTime unless explicitly included.
- If scheduled_execution is True, process only Scheduler-style events lacking eventTime; otherwise, process only real S3 events containing eventTime.

## S3 Inputs and Layout
- The uploaded HTML object key determines the campaign_id as the first path segment and the CSV key is computed by replacing .html with .csv, both retrieved via s3.get_object.
- The config.json is expected at {campaign_id}/config.json and is parsed to drive validation, routing, and post-run status updates.

## Validation
- Basic input validation ensures the event shape contains Records[0].s3.bucket.name and object.key, returning 400 on malformed events.
- The sender_email must be structurally valid per a regex and also verified in SES with get_identity_verification_attributes, requiring VerificationStatus == Success.
- In SES sandbox, recipients must be verified identities, which may cause sends to fail unless production access is granted or recipients are verified.

## Personalization
- The CSV is parsed with csv.DictReader to map header names to values, enabling replacement of {{key}} tokens in both HTML and Subject.
- Token replacement uses re.sub with patterns like {{\s*key\s*}} for each column, producing per-recipient personalized content.

## Email Sending
- Messages are sent with ses.send_email using Source, Destination.ToAddresses, Message.Subject, and Message.Body.Html with UTF-8 charset as shown in SDK documentation.
- Failures are caught per-recipient and aggregated for reporting in the function’s result payload and logs.

## Post-Run Status
- The function updates config.json with status=completed and a last_run block including total_recipients, successful_sends, and failed_sends, and writes it back with s3.put_object.
- This status write is best-effort and logged on failure to avoid masking the primary outcome.

## IAM and Security
- Required permissions include s3:GetObject on campaign keys and s3:PutObject for config.json updates, along with ses:SendEmail and ses:GetIdentityVerificationAttributes.
- SES requires that the From identity is verified, and sandbox mode additionally requires verified recipients, impacting test and production behaviors.

## Error Handling and Observability
- The handler returns structured 4xx messages for validation and retrieval issues, and 5xx for unexpected errors, with logs capturing key identifiers and counts.
- Logging includes campaign_id, object keys, and per-recipient errors to aid triage without exposing sensitive content.
