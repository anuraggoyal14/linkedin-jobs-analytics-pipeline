$ErrorActionPreference = 'Stop'

# Define Variables
$AwsExe = "aws"
$ScriptDir = "C:\your_local_path"
Set-Location -Path $ScriptDir

$Region = "us-east-1"
$RoleName = "glue-linkedin-jobs-role"
$JobName = "linkedin-jobs-etl-job"
$DatabaseName = "linkedin_jobs_db"
$CrawlerName = "linkedin-jobs-processed-crawler"

Write-Host "Checking AWS Configuration..."
$AccountId = (& $AwsExe sts get-caller-identity --query Account --output text 2>$null)

if (-not $AccountId) {
    Write-Host "Failed to get AWS Account ID. Please ensure AWS CLI is configured by running: & `"$AwsExe`" configure"
    exit
}

# Find if we already made a bucket in the last run
$ExistingBucket = (& $AwsExe s3 ls | Select-String "linkedin-jobs-data-lake-")
if ($ExistingBucket) {
    # Extract just the bucket name
    $BucketName = ($ExistingBucket -split ' ')[-1]
    Write-Host "Found existing S3 bucket: $BucketName. Skipping creation and upload step!"
} else {
    $RandomSuffix = Get-Random -Minimum 10000 -Maximum 99999
    $BucketName = "linkedin-jobs-data-lake-$RandomSuffix"
    Write-Host "Creating S3 bucket: $BucketName in region $Region"
    & $AwsExe s3 mb s3://$BucketName --region $Region
    
    Write-Host "Uploading Glue ETL script to S3..."
    & $AwsExe s3 cp glue_etl_job.py s3://$BucketName/scripts/glue_etl_job.py
    
    Write-Host "Uploading raw Dataset to S3..."
    & $AwsExe s3 sync .\Dataset\ s3://$BucketName/raw/
}

Write-Host "Creating IAM Role for AWS Glue..."
$TrustPolicy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "glue.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
"@
# Using ASCII prevents the Ã¯Â»Â¿ (UTF-8 BOM) character from corrupting the AWS CLI JSON parser
$TrustPolicy | Set-Content -Path trust-policy.json -Encoding Ascii

try {
    & $AwsExe iam create-role --role-name $RoleName --assume-role-policy-document file://trust-policy.json | Out-Null
    Write-Host "Role $RoleName created."
} catch {
    Write-Host "Role $RoleName might already exist."
}

Write-Host "Attaching policies to role..."
& $AwsExe iam attach-role-policy --role-name $RoleName --policy-arn arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole
& $AwsExe iam attach-role-policy --role-name $RoleName --policy-arn arn:aws:iam::aws:policy/AmazonS3FullAccess

Write-Host "Waiting 10 seconds for IAM role to propagate..."
Start-Sleep -Seconds 10

Write-Host "Creating AWS Glue Database..."
$DbInput = @"
{
  "Name": "$DatabaseName"
}
"@
$DbInput | Set-Content -Path db-input.json -Encoding Ascii

# We ignore errors here in case the database already exists from a previous run
& $AwsExe glue create-database --database-input file://db-input.json 2>$null

Write-Host "Creating AWS Glue ETL Job..."
$RoleArn = "arn:aws:iam::${AccountId}:role/${RoleName}"

$JobArgs = @"
{
  "--S3_RAW_PATH": "s3://$BucketName/raw",
  "--S3_PROCESSED_PATH": "s3://$BucketName/processed"
}
"@
$JobArgs | Set-Content -Path job-args.json -Encoding Ascii

# Ignore error if job already exists
& $AwsExe glue create-job `
    --name $JobName `
    --role $RoleArn `
    --command "Name=glueetl,ScriptLocation=s3://$BucketName/scripts/glue_etl_job.py,PythonVersion=3" `
    --default-arguments file://job-args.json `
    --glue-version "4.0" `
    --worker-type "G.1X" `
    --number-of-workers 2 2>$null

Write-Host "Starting AWS Glue Job..."
$JobRunResult = & $AwsExe glue start-job-run --job-name $JobName
$JobRunId = ($JobRunResult | ConvertFrom-Json).JobRunId
Write-Host "Job started. RunId: $JobRunId"

Write-Host "Creating AWS Glue Crawler..."
$CrawlerTargets = @"
{
  "S3Targets": [
    {
      "Path": "s3://$BucketName/processed/"
    }
  ]
}
"@
$CrawlerTargets | Set-Content -Path crawler-targets.json -Encoding Ascii

# Ignore error if crawler already exists
& $AwsExe glue create-crawler `
    --name $CrawlerName `
    --role $RoleArn `
    --database-name $DatabaseName `
    --targets file://crawler-targets.json 2>$null

Write-Host "Deployment scripts completed successfully!"

