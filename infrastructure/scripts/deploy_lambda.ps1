$AwsExe = "aws"
$ScriptDir = "C:\your_local_path"
Set-Location -Path $ScriptDir

$RoleName = "linkedin-jobs-lambda-trigger-role"
$PolicyName = "linkedin-jobs-lambda-trigger-policy"
$LambdaName = "linkedin-jobs-trigger-glue"
$BucketName = "your-linkedin-jobs-data-lake"

Write-Host "1. Zipping Lambda function..."
Compress-Archive -Path "lambda_function.py" -DestinationPath "lambda_function.zip" -Force

Write-Host "2. Creating IAM Role for Lambda..."
# Check if role exists
& $AwsExe iam get-role --role-name $RoleName 2>$null
if ($LASTEXITCODE -ne 0) {
    & $AwsExe iam create-role --role-name $RoleName --assume-role-policy-document file://lambda_trust_policy.json > $null
    Start-Sleep -Seconds 5
}
& $AwsExe iam put-role-policy --role-name $RoleName --policy-name $PolicyName --policy-document file://lambda_permissions.json > $null

$RoleArn = (& $AwsExe iam get-role --role-name $RoleName --query Role.Arn --output text)
Write-Host "Role ARN: $RoleArn"

Write-Host "Waiting 10 seconds for IAM Role to propagate..."
Start-Sleep -Seconds 10

Write-Host "3. Creating or Updating Lambda Function..."
& $AwsExe lambda get-function --function-name $LambdaName 2>$null
if ($LASTEXITCODE -ne 0) {
    & $AwsExe lambda create-function `
        --function-name $LambdaName `
        --runtime python3.9 `
        --role $RoleArn `
        --handler lambda_function.lambda_handler `
        --zip-file fileb://lambda_function.zip `
        --timeout 30 > $null
} else {
    & $AwsExe lambda update-function-code `
        --function-name $LambdaName `
        --zip-file fileb://lambda_function.zip > $null
}

Write-Host "Waiting 5 seconds for Lambda to be ready..."
Start-Sleep -Seconds 5

$LambdaArn = (& $AwsExe lambda get-function --function-name $LambdaName --query Configuration.FunctionArn --output text)

Write-Host "4. Granting S3 permission to invoke Lambda..."
# We ignore errors here in case the permission already exists
& $AwsExe lambda add-permission `
    --function-name $LambdaName `
    --statement-id s3-trigger `
    --action "lambda:InvokeFunction" `
    --principal s3.amazonaws.com `
    --source-arn "arn:aws:s3:::$BucketName" 2>$null

Write-Host "5. Configuring S3 Bucket Notification..."
$NotificationJson = @"
{
    "LambdaFunctionConfigurations": [
        {
            "LambdaFunctionArn": "$LambdaArn",
            "Events": ["s3:ObjectCreated:*"],
            "Filter": {
                "Key": {
                    "FilterRules": [
                        {
                            "Name": "prefix",
                            "Value": "raw/"
                        }
                    ]
                }
            }
        }
    ]
}
"@
Set-Content -Path "s3_notification.json" -Value $NotificationJson -Encoding Ascii

& $AwsExe s3api put-bucket-notification-configuration `
    --bucket $BucketName `
    --notification-configuration file://s3_notification.json

Write-Host "Lambda Automation successfully deployed!"

