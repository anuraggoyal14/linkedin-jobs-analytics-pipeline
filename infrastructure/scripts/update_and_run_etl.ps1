$ErrorActionPreference = 'Stop'
$AwsExe = "aws"
$BucketName = "your-linkedin-jobs-data-lake"
$JobName = "linkedin-jobs-etl-job"
$CrawlerName = "linkedin-jobs-processed-crawler"

Write-Host "1. Fixing Athena Query Result Location..."
try {
    & $AwsExe athena update-work-group --work-group primary --configuration-updates "ResultConfigurationUpdates={OutputLocation=s3://$BucketName/athena-results/}"
    Write-Host "Athena successfully configured to save queries to s3://$BucketName/athena-results/"
} catch {
    Write-Host "Failed to update Athena via CLI, you may need to do this manually in the console."
}

Write-Host "2. Uploading modified Data Cleaning ETL script..."
& $AwsExe s3 cp glue_etl_job.py s3://$BucketName/scripts/glue_etl_job.py

Write-Host "3. Restarting AWS Glue Job with new transformations..."
$JobRunResult = & $AwsExe glue start-job-run --job-name $JobName
$JobRunId = ($JobRunResult | ConvertFrom-Json).JobRunId
Write-Host "Job started. RunId: $JobRunId"

Write-Host "Complete! The new data cleaning job is now running."

