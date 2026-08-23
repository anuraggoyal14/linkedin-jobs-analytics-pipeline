$AwsExe = "aws"
Write-Host "--- Checking Glue Job Status ---"
$JobRun = & $AwsExe glue get-job-runs --job-name "linkedin-jobs-etl-job" --max-results 1 | ConvertFrom-Json
$State = $JobRun.JobRuns[0].JobRunState
$ErrorMsg = $JobRun.JobRuns[0].ErrorMessage
Write-Host "State: $State"
if ($ErrorMsg) { Write-Host "Error: $ErrorMsg" }

Write-Host "`n--- Checking Glue Tables ---"
& $AwsExe glue get-tables --database-name "linkedin_jobs_db" --query "TableList[*].Name" --output table

