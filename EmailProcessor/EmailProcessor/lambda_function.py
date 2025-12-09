import json
import boto3
from converter import json_to_html

s3_client = boto3.client('s3')

def lambda_handler(event, context):
    bucket = event['Records'][0]['s3']['bucket']['name']
    json_key = event['Records'][0]['s3']['object']['key']

    if not json_key.endswith('.json'):
        return {
            'statusCode': 200,
            'body': json.dumps('Not a JSON file')
        }
    
    json_object = s3_client.get_object(Bucket=bucket, Key=json_key)
    json_content = json.loads(json_object['Body'].read().decode('utf-8'))

    # ✅ Handle all structure variations
    if isinstance(json_content, dict):
        if 'html_structure' in json_content:
            html_structure = json_content['html_structure']
        elif 'json_content' in json_content:
            html_structure = json_content['json_content']
        else:
            return {
                'statusCode': 400,
                'body': json.dumps('Invalid JSON format: missing html_structure or json_content key')
            }
    elif isinstance(json_content, list):
        html_structure = json_content
    else:
        return {
            'statusCode': 400,
            'body': json.dumps('Invalid JSON format: root element must be object or list')
        }

    html_content = json_to_html(html_structure)

    html_key = json_key.replace('.json', '.html')
    s3_client.put_object(
        Bucket=bucket, 
        Key=html_key, 
        Body=html_content, 
        ContentType='text/html'
    )

    return {
        'statusCode': 200,
        'body': json.dumps(f'HTML file created: {html_key}')
    }
