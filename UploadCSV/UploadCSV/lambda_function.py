import json
import boto3
import base64
import re
from botocore.exceptions import ClientError

s3_client = boto3.client('s3')


def lambda_handler(event, context):
    bucket = 'email-campaign-bucket'
    
    try:
        # Parse multipart/form-data
        body = event['body']
        if event.get('isBase64Encoded', False):
            body = base64.b64decode(body).decode('utf-8')
        
        # Extract boundary from content-type header
        content_type = event['headers'].get('content-type', '') or event['headers'].get('Content-Type', '')
        if 'boundary=' not in content_type:
            return {
                'statusCode': 400,
                'body': json.dumps('Missing boundary in Content-Type header')
            }
        
        boundary = content_type.split('boundary=')[1].strip()
        if boundary.startswith('"') and boundary.endswith('"'):
            boundary = boundary[1:-1]  # Remove quotes if present
        
        # Parse multipart data
        campaign_id, csv_content = parse_multipart_data(body, boundary)
        
        if not campaign_id:
            return {
                'statusCode': 400,
                'body': json.dumps('Missing campaign_id field')
            }
        
        if not csv_content:
            return {
                'statusCode': 400,
                'body': json.dumps('Missing or empty csv_file')
            }
        
        # Check if campaign folder exists
        folder_key = f"{campaign_id}/"
        try:
            s3_client.head_object(Bucket=bucket, Key=folder_key)
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return {
                    'statusCode': 404,
                    'body': json.dumps(f'Campaign folder {campaign_id} not found')
                }
            elif e.response['Error']['Code'] == '403':
                return {
                    'statusCode': 403,
                    'body': json.dumps('Access denied to S3 bucket')
                }
            else:
                raise e
        
        # Upload CSV file
        csv_key = f"{campaign_id}/content.csv"
        s3_client.put_object(
            Bucket=bucket,
            Key=csv_key,
            Body=csv_content,
            ContentType='text/csv'
        )
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': f'CSV file uploaded successfully to {csv_key}',
                'campaign_id': campaign_id,
                'csv_size': len(csv_content)
            })
        }
        
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps(f'Error processing request: {str(e)}')
        }


def parse_multipart_data(body, boundary):
    """
    Parse multipart/form-data to extract campaign_id and csv_file content
    """
    campaign_id = None
    csv_content = None
    
    # Split the body by boundary
    boundary_marker = f'--{boundary}'
    parts = body.split(boundary_marker)
    
    for part in parts:
        # Skip empty parts and end boundary
        if not part.strip() or part.strip() == '--':
            continue
        
        # Find headers and content separator
        if '\r\n\r\n' in part:
            headers_section, content_section = part.split('\r\n\r\n', 1)
        elif '\n\n' in part:
            headers_section, content_section = part.split('\n\n', 1)
        else:
            continue
        
        # Look for Content-Disposition header to get field name
        content_disposition_match = re.search(
            r'Content-Disposition:.*?name="([^"]+)"',
            headers_section,
            re.IGNORECASE
        )
        
        if not content_disposition_match:
            continue
        
        field_name = content_disposition_match.group(1)
        
        # Clean the content by removing trailing boundary markers and whitespace
        content = content_section.rstrip()
        
        # Remove trailing '--' that might be part of boundary
        if content.endswith('--'):
            content = content[:-2].rstrip()
        
        # Remove any trailing \r\n-- pattern
        content = re.sub(r'\r?\n--$', '', content)
        
        if field_name == 'campaign_id':
            campaign_id = content.strip()
        elif field_name == 'csv_file':
            csv_content = content
    
    return campaign_id, csv_content
