import boto3
import json

def lambda_handler(event, context):
    print("Received event: " + json.dumps(event, indent=2))
    
    # Check if this is an S3 event
    if 'Records' in event and len(event['Records']) > 0:
        bucket = event['Records'][0]['s3']['bucket']['name']
        key = event['Records'][0]['s3']['object']['key']
        print(f"File uploaded: {bucket}/{key}")
        
        # Only trigger if uploaded to the raw/ folder
        if key.startswith('raw/'):
            glue = boto3.client('glue')
            job_name = 'linkedin-jobs-etl-job'
            
            print(f"Triggering Glue Job: {job_name}")
            response = glue.start_job_run(JobName=job_name)
            
            run_id = response['JobRunId']
            print(f"Successfully started Glue Job with Run ID: {run_id}")
            return {
                'statusCode': 200,
                'body': json.dumps(f'Glue job triggered with Run ID: {run_id}')
            }
        else:
            print("File not in 'raw/' prefix. Ignoring.")
            return {
                'statusCode': 200,
                'body': json.dumps('Ignored non-raw file upload.')
            }
    
    return {
        'statusCode': 400,
        'body': json.dumps('Invalid event format.')
    }

