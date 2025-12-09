import json
import boto3

s3_client = boto3.client('s3')

def lambda_handler(event, context):
    bucket = 'email-campaign-bucket'
    body = json.loads(event['body'])
    
    campaign_id = body.get('campaign_id')
    json_content = body.get('json_content')
    
    if not all([campaign_id, json_content]):
        return {
            'statusCode': 400,
            'body': json.dumps('Missing required fields: campaign_id, json_content')
        }
    
    folder_key = f"{campaign_id}/"
    try:
        s3_client.head_object(Bucket=bucket, Key=folder_key)
    except s3_client.exceptions.ClientError as e:
        if e.response['Error']['Code'] == '404':
            return {
                'statusCode': 404,
                'body': json.dumps(f'Campaign folder {campaign_id} not found')
            }
        raise e
    
    json_key = f"{campaign_id}/content.json"
    s3_client.put_object(
        Bucket=bucket,
        Key=json_key,
        Body=json.dumps(json_content),
        ContentType='application/json'
    )
    
    return {
        'statusCode': 200,
        'body': json.dumps(f'JSON file uploaded to {json_key}')
    }