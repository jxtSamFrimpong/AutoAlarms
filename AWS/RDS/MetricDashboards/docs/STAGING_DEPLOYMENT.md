# Staging Deployment Guide

## Prerequisites

1. **AWS Account Access**
   - Staging AWS account with appropriate permissions
   - AWS CLI configured with credentials
   - Region: `eu-west-1` (configurable via `staging.tfvars`)

2. **Terraform Setup**
   - Terraform >= 1.11 installed (required for S3 native state locking)
   - AWS provider ~5.0

3. **S3 Backend Setup**
   - S3 bucket created: `autoalarms-terraform-state-734148814746`
   - Encryption enabled on S3 bucket
   - Terraform will use S3 native locking (no DynamoDB needed)

4. **RDS Test Infrastructure**
   - 5-10 RDS instances created in staging account
   - Various engines: PostgreSQL, MySQL, MariaDB, SQL Server, Oracle
   - See `STAGING_SETUP.md` for instance creation steps

---

## Deployment Steps

### Step 1: Clone and Navigate

```bash
cd /Users/jxtsamfrimpong/Dev/Products/AutoAlarms/AWS/RDS/MetricDashboards/infrastructure
```

### Step 2: Initialize Terraform

```bash
terraform init -backend-config=environments/staging.backend.hcl
```

This will:

- Download AWS and archive providers
- Create S3 state file at `s3://autoalarms-terraform-state-734148814746/rds/staging/terraform.tfstate`
- Enable S3 native state locking (Terraform >= 1.11 feature, no DynamoDB needed)

### Step 3: Validate Configuration

```bash
terraform validate
terraform fmt -recursive
```

Verify no syntax errors and consistent formatting.

### Step 4: Plan Deployment

```bash
terraform plan -var-file=environments/staging.tfvars -out=tfplan
```

Review the plan carefully. Expected resources:

- 1 IAM role (lambda-execution-role)
- 1 IAM policy (inline policy for Lambda)
- 1 Lambda function (rds-dashboard-updater)
- 1 CloudWatch Log Group
- 2 EventBridge rules (lifecycle + scheduled)
- 3 Lambda permissions (EventBridge invocation rights)

### Step 5: Apply Configuration

```bash
terraform apply tfplan
```

**Do NOT use `-auto-approve`** - Always review plan first.

This will:

- Create Lambda function with environment variables
- Create EventBridge rules for RDS events and hourly schedule
- Create IAM role with least-privilege permissions
- Create CloudWatch Log Group for Lambda logs

### Step 6: Verify Deployment

```bash
terraform output
```

Expected outputs:

- `lambda_function_name`: `rds-dashboard-updater`
- `dashboard_url`: Direct link to CloudWatch dashboard
- `log_group_name`: `/aws/lambda/rds-dashboard-updater`
- `lifecycle_rule_arn`: EventBridge rule for RDS events
- `scheduled_rule_arn`: EventBridge hourly rule

---

## Manual Testing

### Test 1: Invoke Lambda Manually

```bash
aws lambda invoke \
  --function-name rds-dashboard-updater \
  --region eu-west-1 \
  response.json

cat response.json
```

Expected response:

```json
{
  "statusCode": 200,
  "body": "RDS-AutoDashboard-Staging"
}
```

### Test 2: Check CloudWatch Logs

```bash
aws logs tail /aws/lambda/rds-dashboard-updater --region eu-west-1 --follow
```

Expected log output:

```
INFO:root:Discovering RDS instances...
INFO:root:Found N instances: [instance-1, instance-2, ...]
INFO:root:Building dashboard with N instances...
INFO:root:Dashboard updated successfully: RDS-AutoDashboard-Staging
```

### Test 3: View Dashboard

```bash
# Open CloudWatch dashboard in browser
open "https://eu-west-1.console.aws.amazon.com/cloudwatch/home?region=eu-west-1#dashboards:name=RDS-AutoDashboard-Staging"
```

Verify:

- Dashboard displays without errors
- All widgets are visible
- Metrics are showing data
- Threshold annotations are visible
- All RDS instances appear in the metrics

### Test 4: Verify EventBridge Triggers

```bash
# Check lifecycle rule
aws events describe-rule \
  --name rds-dashboard-updater-lifecycle \
  --region eu-west-1

# Check scheduled rule
aws events describe-rule \
  --name rds-dashboard-updater-scheduled \
  --region eu-west-1
```

Both should show `State: ENABLED`.

---

## Troubleshooting

### Issue: Terraform init fails with S3 error

**Symptoms**: `AccessDenied` or `NoSuchBucket`

**Solutions**:

1. Verify S3 bucket exists: `aws s3 ls --profile paula | grep autoalarms-terraform-state`
2. Verify IAM permissions on bucket
3. Check AWS credentials: `aws sts get-caller-identity --profile paula`

### Issue: Lambda invocation fails with permission error

**Symptoms**: `User: ... is not authorized to perform: rds:DescribeDBInstances`

**Solutions**:

1. Verify IAM policy was created:
   ```bash
   aws iam get-role-policy \
     --role-name rds-dashboard-updater-role \
     --policy-name RDSDashboardUpdaterPolicy
   ```
2. Verify policy includes `rds:DescribeDBInstances` action
3. If policy missing, IAM creation failed. Check Terraform logs:
   ```bash
   terraform apply -var-file=environments/staging.tfvars -auto-approve
   ```

### Issue: Dashboard not appearing in CloudWatch

**Symptoms**: Dashboard URL shows "Dashboard does not exist"

**Solutions**:

1. Check Lambda execution succeeded:
   ```bash
   aws logs tail /aws/lambda/rds-dashboard-updater --region eu-west-1
   ```
2. Look for error messages in logs (check for `ValueError` regarding 33-instance limit)
3. Verify dashboard name matches Lambda env var:
   ```bash
   aws lambda get-function-configuration \
     --function-name rds-dashboard-updater \
     --region eu-west-1 | jq .Environment.Variables
   ```
4. Manually invoke Lambda:
   ```bash
   aws lambda invoke --function-name rds-dashboard-updater response.json
   ```

### Issue: EventBridge rule not triggering Lambda

**Symptoms**: Lambda not invoked on RDS instance changes

**Solutions**:

1. Verify Lambda permission created:
   ```bash
   aws lambda get-policy \
     --function-name rds-dashboard-updater \
     --region eu-west-1
   ```
2. Verify EventBridge rule is enabled:
   ```bash
   aws events describe-rule --name rds-dashboard-updater-lifecycle
   ```
3. Check CloudWatch Logs for any invocation attempts
4. Create test RDS instance to trigger event

---

## Deployment Cleanup

To destroy staging infrastructure and stop incurring costs:

```bash
terraform destroy -var-file=environments/staging.tfvars
```

**WARNING**: This will delete:

- Lambda function
- CloudWatch Log Group
- IAM role and policy
- EventBridge rules
- **BUT NOT**: RDS instances or S3 state file

To completely clean up state:

```bash
# Delete state file (careful!)
aws s3 rm s3://autoalarms-terraform-state-734148814746/rds/staging/terraform.tfstate --profile paula
```

Note: S3 native locking (`use_lockfile = true`) automatically handles lock cleanup when no locks remain.

---

## Next Steps

After successful deployment to staging:

1. Proceed to `tests/performance/` for performance benchmarking
2. Manual validation checklist in `STAGING_VALIDATION_RESULTS.md`
3. Document any issues or improvements for Phase 4 production deployment
