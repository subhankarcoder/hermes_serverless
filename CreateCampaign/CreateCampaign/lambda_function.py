import json
import boto3
import uuid
from botocore.exceptions import ClientError
import logging
from datetime import datetime, timezone
import re

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client('s3')
scheduler_client = boto3.client('scheduler')

def lambda_handler(event, context):
    try:
        bucket = 'email-campaign-bucket'
        
        try:
            body = json.loads(event['body'])
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Invalid JSON in request body: {str(e)}")
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Invalid JSON in request body'})
            }

        campaign_name = body.get('campaign_name')
        campaign_id = body.get('campaign_id', str(uuid.uuid4()))
        created_at = body.get('createdAt')
        subject = body.get('subject')
        sender_email = body.get('sender_email')
        description = body.get('description', 'No description provided')
        campaign_template = body.get('campaign_template')
        schedule_time = body.get('schedule_time')
        tags = body.get('tags', [])

        # Validate required fields
        if not all([campaign_name, created_at, subject, sender_email, campaign_template, schedule_time]):
            missing_fields = []
            if not campaign_name: missing_fields.append('campaign_name')
            if not created_at: missing_fields.append('createdAt')
            if not subject: missing_fields.append('subject')
            if not sender_email: missing_fields.append('sender_email')
            if not campaign_template: missing_fields.append('campaign_template')
            if not schedule_time: missing_fields.append('schedule_time')
            
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': f'Missing required fields: {", ".join(missing_fields)}'
                })
            }
        
        # Validate email format
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, sender_email):
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': f'Invalid sender email format: {sender_email}'
                })
            }
        
        # Validate campaign_template
        valid_templates = ['Newsletter', 'Promotional', 'Announcement', 'Welcome', 'Follow-up', 'Event', 'Survey', 'Other']
        if campaign_template not in valid_templates:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': f'Invalid campaign_template. Must be one of: {", ".join(valid_templates)}'
                })
            }
        
        # Validate schedule_time
        scheduled_execution = False
        schedule_timestamp = None
        
        if schedule_time != 'now':
            try:
                # Try to parse as ISO 8601 timestamp
                schedule_timestamp = datetime.fromisoformat(schedule_time.replace('Z', '+00:00'))
                current_time = datetime.now(timezone.utc)
                
                if schedule_timestamp <= current_time:
                    return {
                        'statusCode': 400,
                        'headers': {
                            'Content-Type': 'application/json',
                            'Access-Control-Allow-Origin': '*'
                        },
                        'body': json.dumps({
                            'error': 'schedule_time must be in the future or "now"'
                        })
                    }
                
                scheduled_execution = True
                logger.info(f"Campaign scheduled for: {schedule_timestamp}")
                
            except ValueError as e:
                return {
                    'statusCode': 400,
                    'headers': {
                        'Content-Type': 'application/json',
                        'Access-Control-Allow-Origin': '*'
                    },
                    'body': json.dumps({
                        'error': 'Invalid schedule_time format. Use "now" or ISO 8601 timestamp (e.g., "2024-12-25T10:00:00Z")'
                    })
                }
        
        # Validate tags
        if not isinstance(tags, list):
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'tags must be an array of strings'
                })
            }
        
        # Validate each tag is a string
        for i, tag in enumerate(tags):
            if not isinstance(tag, str):
                return {
                    'statusCode': 400,
                    'headers': {
                        'Content-Type': 'application/json',
                        'Access-Control-Allow-Origin': '*'
                    },
                    'body': json.dumps({
                        'error': f'Tag at index {i} must be a string'
                    })
                }
        
        folder_key = f"{campaign_id}/"
        config_key = f"{campaign_id}/config.json"
        
        # Check if campaign already exists
        try:
            s3_client.head_object(Bucket=bucket, Key=config_key)
            logger.warning(f"Campaign {campaign_id} already exists")
            return {
                'statusCode': 409,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': f'Campaign {campaign_id} already exists'
                })
            }
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                pass  # Campaign doesn't exist, continue
            elif error_code == '403':
                logger.error("Access denied to S3 bucket")
                return {
                    'statusCode': 403,
                    'headers': {
                        'Content-Type': 'application/json',
                        'Access-Control-Allow-Origin': '*'
                    },
                    'body': json.dumps({'error': 'Access denied to S3 bucket'})
                }
            else:
                logger.error(f"Unexpected S3 error: {str(e)}")
                raise e
        
        # Create campaign configuration
        campaign_config = {
            'campaign_id': campaign_id,
            'campaign_name': campaign_name,
            'created_at': created_at,
            'subject': subject,
            'sender_email': sender_email,
            'description': description,
            'campaign_template': campaign_template,
            'schedule_time': schedule_time,
            'tags': tags,
            'status': 'created',
            'folder_path': folder_key,
            'scheduled_execution': scheduled_execution
        }
        
        if scheduled_execution:
            campaign_config['scheduled_timestamp'] = schedule_timestamp.isoformat()
        
        try:
            # Create S3 folder and config file
            s3_client.put_object(
                Bucket=bucket,
                Key=folder_key,
                Body='',
                ContentType='application/x-directory'
            )
            
            s3_client.put_object(
                Bucket=bucket,
                Key=config_key,
                Body=json.dumps(campaign_config, indent=2),
                ContentType='application/json'
            )
            
            logger.info(f"Campaign {campaign_id} created successfully")
            
            # If scheduled execution, create EventBridge schedule
            schedule_arn = None
            if scheduled_execution:
                schedule_arn = create_eventbridge_schedule(campaign_id, campaign_name, schedule_timestamp, bucket)
                if schedule_arn:
                    campaign_config['schedule_arn'] = schedule_arn
                    # Update config with schedule ARN
                    s3_client.put_object(
                        Bucket=bucket,
                        Key=config_key,
                        Body=json.dumps(campaign_config, indent=2),
                        ContentType='application/json'
                    )
            
            response_body = {
                'message': 'Campaign created successfully',
                'campaign_id': campaign_id,
                'campaign_name': campaign_name,
                'campaign_template': campaign_template,
                'schedule_time': schedule_time,
                'tags': tags,
                'folder_path': folder_key,
                'config_path': config_key,
                'scheduled_execution': scheduled_execution
            }
            
            if schedule_arn:
                response_body['schedule_arn'] = schedule_arn
            
            return {
                'statusCode': 201,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps(response_body)
            }
            
        except ClientError as e:
            logger.error(f"Failed to create campaign files: {str(e)}")
            return {
                'statusCode': 500,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Failed to create campaign files in S3'
                })
            }
        
    except Exception as e:
        logger.error(f"Unexpected error in lambda_handler: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Internal server error'
            })
        }

def create_eventbridge_schedule(campaign_id, campaign_name, schedule_timestamp, bucket):
    """Create EventBridge schedule for delayed campaign execution"""
    try:
        schedule_name = f"email-campaign-{campaign_id}"
        
        # Get the EmailConsumer Lambda ARN (you'll need to replace this with your actual ARN)
        # You can get this from AWS Lambda console or use boto3 to get it dynamically
        email_consumer_lambda_arn = f"arn:aws:lambda:ap-south-1:251541837871:function:EmailConsumer"
        
        # Create the schedule expression (one-time execution)
        schedule_expression = f"at({schedule_timestamp.strftime('%Y-%m-%dT%H:%M:%S')})"
        
        # Create the target payload (simulating S3 event)
        target_payload = {
            "Records": [
                {
                    "s3": {
                        "bucket": {
                            "name": bucket
                        },
                        "object": {
                            "key": f"{campaign_id}/content.html"
                        }
                    }
                }
            ]
        }
        
        # Create the schedule
        response = scheduler_client.create_schedule(
            Name=schedule_name,
            Description=f"Scheduled email campaign execution for '{campaign_name}'",
            ScheduleExpression=schedule_expression,
            State='ENABLED',
            ActionAfterCompletion='DELETE',
            Target={
                'Arn': email_consumer_lambda_arn,
                'RoleArn': f"arn:aws:iam::{boto3.client('sts').get_caller_identity()['Account']}:role/EventBridgeSchedulerExecutionRole",
                'Input': json.dumps(target_payload)
            },
            FlexibleTimeWindow={
                'Mode': 'OFF'
            }
        )
        
        schedule_arn = response['ScheduleArn']
        logger.info(f"Created EventBridge schedule: {schedule_name} with ARN: {schedule_arn}")
        return schedule_arn
        
    except ClientError as e:
        logger.error(f"Failed to create EventBridge schedule: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error creating schedule: {str(e)}")
        return None