import json
import boto3
import csv
import io
import re
import logging
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client('s3')
ses_client = boto3.client('ses')

def lambda_handler(event, context):
    try:
        logger.info("Received event: " + json.dumps(event))

        # Extract S3 info from the event
        try:
            bucket = event['Records'][0]['s3']['bucket']['name']
            html_key = event['Records'][0]['s3']['object']['key']
        except (KeyError, IndexError) as e:
            logger.error(f"Invalid event structure: {str(e)}")
            return {
                'statusCode': 400,
                'body': json.dumps('Invalid event structure')
            }

        logger.info(f"Processing file: {html_key} from bucket: {bucket}")

        if not html_key.endswith('.html'):
            logger.info("File is not an HTML file, skipping processing")
            return {
                'statusCode': 200,
                'body': json.dumps('Not an HTML file - skipping processing')
            }

        # Get campaign ID and config file path
        path_parts = html_key.split('/')
        if len(path_parts) < 2:
            logger.error(f"Invalid file path structure: {html_key}")
            return {
                'statusCode': 400,
                'body': json.dumps('Invalid file path structure')
            }

        campaign_id = path_parts[0]
        config_key = f"{campaign_id}/config.json"
        logger.info(f"Campaign ID: {campaign_id}")
        logger.info(f"Config file: {config_key}")

        # Load config.json from S3
        try:
            config_object = s3_client.get_object(Bucket=bucket, Key=config_key)
            config_content = config_object['Body'].read().decode('utf-8')
            campaign_config = json.loads(config_content)
            logger.info("Successfully loaded campaign configuration")
        except s3_client.exceptions.NoSuchKey:
            logger.error(f"Campaign config file not found: {config_key}")
            return {'statusCode': 400, 'body': json.dumps('Campaign configuration file not found')}
        except ClientError as e:
            logger.error(f"Failed to get campaign config: {str(e)}")
            return {'statusCode': 400, 'body': json.dumps('Failed to retrieve campaign configuration')}
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config file: {str(e)}")
            return {'statusCode': 400, 'body': json.dumps('Invalid campaign configuration format')}

        # Determine allowed trigger based on schedule_time
        schedule_time = campaign_config.get('schedule_time', 'now')
        scheduled_execution = campaign_config.get('scheduled_execution', False)

        # Logic: If scheduled_execution is True, allow only EventBridge simulated S3 event
        if scheduled_execution:
            # Heuristic: EventBridge events use simulated bucket/object names, real S3 events come with extra metadata like eventTime
            if 'eventTime' in event['Records'][0]:
                logger.warning("Skipping S3-triggered event for scheduled campaign (schedule_time is not 'now')")
                return {'statusCode': 200, 'body': json.dumps('Skipping S3-triggered event for scheduled campaign')}
        else:
            # If not scheduled, and invoked via EventBridge (missing eventTime), skip
            if 'eventTime' not in event['Records'][0]:
                logger.warning("Skipping EventBridge-triggered event for immediate campaign (schedule_time is 'now')")
                return {'statusCode': 200, 'body': json.dumps('Skipping EventBridge-triggered event for immediate campaign')}

        # Proceed with email sending
        sender_email = campaign_config.get('sender_email')
        subject = campaign_config.get('subject')
        campaign_name = campaign_config.get('campaign_name')

        if not sender_email or not subject:
            logger.error("Missing required campaign configuration")
            return {'statusCode': 400, 'body': json.dumps('Missing required campaign configuration')}

        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, sender_email):
            logger.error(f"Invalid sender email format: {sender_email}")
            return {'statusCode': 400, 'body': json.dumps(f'Invalid sender email format: {sender_email}')}

        try:
            verification_response = ses_client.get_identity_verification_attributes(Identities=[sender_email])
            verification_status = verification_response.get('VerificationAttributes', {}).get(sender_email, {}).get('VerificationStatus')
            if verification_status != 'Success':
                logger.error(f"Sender email not verified in SES: {sender_email}")
                return {'statusCode': 400, 'body': json.dumps(f'Sender email not verified in SES: {sender_email}')}
        except ClientError as e:
            logger.error(f"Failed to check sender email verification: {str(e)}")
            return {'statusCode': 400, 'body': json.dumps('Failed to verify sender email status')}

        # Load HTML content
        try:
            html_object = s3_client.get_object(Bucket=bucket, Key=html_key)
            html_content = html_object['Body'].read().decode('utf-8')
        except ClientError as e:
            logger.error(f"Failed to get HTML file: {str(e)}")
            return {'statusCode': 400, 'body': json.dumps('Failed to retrieve HTML template')}

        # Load CSV
        csv_key = html_key.replace('.html', '.csv')
        try:
            csv_object = s3_client.get_object(Bucket=bucket, Key=csv_key)
            csv_content = csv_object['Body'].read().decode('utf-8')
        except s3_client.exceptions.NoSuchKey:
            logger.error(f"CSV file not found: {csv_key}")
            return {'statusCode': 400, 'body': json.dumps('Corresponding CSV file not found')}
        except ClientError as e:
            logger.error(f"Failed to get CSV file: {str(e)}")
            return {'statusCode': 400, 'body': json.dumps('Failed to retrieve CSV file')}

        csv_reader = csv.DictReader(io.StringIO(csv_content))
        csv_rows = list(csv_reader)
        total_rows = len(csv_rows)
        logger.info(f"Total recipients in CSV: {total_rows}")
        if total_rows == 0:
            return {'statusCode': 400, 'body': json.dumps('No recipients found in CSV')}

        success_count = 0
        error_count = 0
        errors = []

        for idx, row in enumerate(csv_rows, 1):
            recipient_email = row.get('email', '').strip()
            if not recipient_email or not re.match(email_pattern, recipient_email):
                errors.append(f"Row {idx}: Invalid or missing email '{recipient_email}'")
                error_count += 1
                continue

            personalized_html = html_content
            personalized_subject = subject
            for key, value in row.items():
                if value:
                    placeholder = r'{{\s*' + re.escape(key) + r'\s*}}'
                    personalized_html = re.sub(placeholder, str(value), personalized_html)
                    personalized_subject = re.sub(placeholder, str(value), personalized_subject)

            try:
                ses_client.send_email(
                    Source=sender_email,
                    Destination={'ToAddresses': [recipient_email]},
                    Message={
                        'Subject': {'Data': personalized_subject, 'Charset': 'UTF-8'},
                        'Body': {'Html': {'Data': personalized_html, 'Charset': 'UTF-8'}}
                    }
                )
                success_count += 1
            except ClientError as e:
                logger.error(f"SES error for {recipient_email}: {str(e)}")
                error_count += 1
                errors.append(f"{recipient_email}: {str(e)}")

        logger.info(f"Email send complete. Success: {success_count}, Failed: {error_count}")

        # Update status in config
        try:
            campaign_config['status'] = 'completed'
            campaign_config['last_run'] = {
                'total_recipients': total_rows,
                'successful_sends': success_count,
                'failed_sends': error_count
            }

            s3_client.put_object(
                Bucket=bucket,
                Key=config_key,
                Body=json.dumps(campaign_config, indent=2),
                ContentType='application/json'
            )
        except Exception as e:
            logger.warning(f"Could not update campaign status: {str(e)}")

        result = {
            'message': 'Email processing completed',
            'campaign_id': campaign_id,
            'campaign_name': campaign_name,
            'successful_sends': success_count,
            'failed_sends': error_count
        }

        if errors:
            result['errors'] = errors[:5]

        return {'statusCode': 200, 'body': json.dumps(result)}

    except Exception as e:
        logger.error(f"Unhandled error: {str(e)}")
        return {'statusCode': 500, 'body': json.dumps(f'Internal server error: {str(e)}')}
