# Architectural Decision Record (ADR)

## Title
Email campaign consumer Lambda using S3-sourced HTML/CSV and Amazon SES with trigger discrimination between S3 events and EventBridge schedules

## Status
Accepted

## Context
Campaign content is uploaded to S3 as a per-campaign HTML template and a companion CSV of recipients/variables, and a consumer Lambda must render personalized messages and send via Amazon SES.
The Lambda can be invoked by a real S3 event notification (object-created) that includes an eventTime field, or by EventBridge Scheduler passing a simulated S3-style payload to the function input, necessitating logic to route only the intended trigger based on the campaign configuration.
Amazon SES requires the sender identity to be verified and, if the account is in the sandbox, also restricts recipients to verified identities, so the function validates SES identity status before send.

## Decision
- Load campaign configuration and content from S3 using get_object, with keys derived from the uploaded HTML path to locate {campaign_id}/config.json and the matching CSV, and parse the JSON and CSV for use.
- Discriminate triggers by reading scheduled_execution from config and checking presence of eventTime in the event record, processing only real S3 events for immediate campaigns and only simulated events for scheduled campaigns.
- Validate sender_email using a simple regex and verify SES identity via get_identity_verification_attributes, rejecting if VerificationStatus is not Success.
- Personalize the HTML body and Subject by substituting {{key}} tokens using Python’s re.sub against CSV row values.
- Send each message using SES send_email with HTML body and UTF-8 charset, recording successes and failures for reporting.
- Persist execution status and counts back to S3 by writing the updated config.json via put_object.

## Consequences
- Pros: Simple, fully managed pipeline using native services (S3, Lambda, SES) with minimal dependencies and straightforward per-recipient personalization.
- Cons: Per-recipient SES calls can be slower and costlier than batch APIs or templated/bulk operations when sending at high volume.
- Operational: SES sandbox accounts require verifying both sender and recipients, which can block sends until production access is granted.
- Reliability: Simulated S3 events from Scheduler won’t include S3’s eventTime, so the heuristic must be maintained with awareness that only real S3 notifications carry that field.

## Alternatives Considered
- Use SES templates and SendBulkTemplatedEmail or SESv2 bulk APIs to reduce per-send overhead and manage personalization server-side.
- Use a single CSV parsing pass to generate batched sends via SESv2 where feasible, trading simplicity for throughput.
- Trigger via native S3 event notification directly to Lambda for “now” runs and use EventBridge Scheduler Input to pass an S3-like payload for scheduled runs, which the current approach already supports.
