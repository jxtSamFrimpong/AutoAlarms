# RDS Auto-Alarms Quick Start Guide

## 🚀 Quick Start (5 minutes)

### 1. Test Locally with LocalStack

```bash
# Navigate to RDS directory
cd /home/jxtsamfrimpong/Dev/hubtel/IaC/Common/Cloudwatch/AutoAlarms/RDS

# Start LocalStack and run tests
./tests/run_tests.sh
```

This will:
- ✅ Start LocalStack in Docker
- ✅ Deploy Lambda functions
- ✅ Create test RDS instances/clusters
- ✅ Verify alarm creation
- ✅ Verify alarm deletion
- ✅ Test refresh flow

### 2. Deploy to AWS

```bash
# Initialize Terraform
terraform init

# Review plan
terraform plan

# Deploy
terraform apply -auto-approve
```

### 3. Test in AWS

```bash
# Create a test RDS instance
aws rds create-db-instance \
  --db-instance-identifier test-mysql-db \
  --db-instance-class db.t3.micro \
  --engine mysql \
  --master-username admin \
  --master-user-password MyPassword123 \
  --allocated-storage 20

# Wait 2-3 minutes, then check CloudWatch alarms
aws cloudwatch describe-alarms \
  --alarm-name-prefix "aws/rds test-mysql-db"

# You should see alarms for:
# - CPUUtilization
# - DatabaseConnections
# - FreeableMemory
# - FreeStorageSpace
# - ReadLatency
# - WriteLatency
```

## 📊 What Gets Created

### For RDS Instances

**Base Alarms (All Engines):**
- CPUUtilization >= 80%
- DatabaseConnections >= 80% of max
- FreeableMemory <= 10% of total
- FreeStorageSpace <= 10% of allocated
- ReadLatency >= 10ms
- WriteLatency >= 10ms

**MySQL/MariaDB Additional:**
- ReplicaLag >= 300s
- BinLogDiskUsage >= 80%

**PostgreSQL Additional:**
- ReplicaLag >= 300s
- MaximumUsedTransactionIDs >= 1B

### For Aurora Clusters

**Cluster-Level Alarms:**
- AuroraReplicaLag >= 1000ms
- AuroraReplicaLagMaximum >= 5000ms
- BufferCacheHitRatio < 90%
- Plus all base alarms

**Instance-Level Alarms:**
- All base alarms for each cluster member

## 🧪 LocalStack Test Commands

```bash
# Run all tests
./tests/run_tests.sh

# Clean up old resources
./tests/run_tests.sh cleanup

# View LocalStack logs
./tests/run_tests.sh logs

# Stop LocalStack
./tests/run_tests.sh stop

# Restart LocalStack
./tests/run_tests.sh restart
```

## 🔧 Configuration Examples

### Change Refresh Schedule (Every 2 Minutes for Testing)

Edit `variables.tf`:

```hcl
variable "refresh_lambda" {
  default = {
    function_name       = "rds-autoalarms-refresh"
    handler             = "main.lambda_handler"
    runtime             = "python3.12"
    timeout             = 900
    memory_size         = 256
    schedule_expression = "cron(*/2 * * * ? *)"  # Every 2 minutes
  }
}
```

### Custom Threshold for CPU

Create `terraform.tfvars`:

```hcl
custom_metrics = {
  "CPUUtilization" = {
    threshold           = 90
    period              = 600
    evaluation_periods  = 3
    datapoints_to_alarm = 3
    statistic           = "Average"
    comparison_operator = "GreaterThanThreshold"
    treat_missing_data  = "notBreaching"
    description         = "High CPU utilization"
    unit                = "Percent"
  }
}
```

### Different Alarm Actions per Environment

```hcl
# Dev
alarm_actions = ["arn:aws:sns:eu-west-1:364122415369:dev-alerts"]

# Prod
alarm_actions = [
  "arn:aws:sns:eu-west-1:482004427340:prod-alerts",
  "arn:aws:sns:eu-west-1:482004427340:pagerduty-critical"
]
```

## 📋 Monitoring Your Alarms

### View All RDS Alarms

```bash
aws cloudwatch describe-alarms \
  --alarm-name-prefix "aws/rds" \
  --query 'MetricAlarms[*].[AlarmName,StateValue,StateReason]' \
  --output table
```

### Check Lambda Execution

```bash
# Creation Lambda logs
aws logs tail /aws/lambda/rds-autoalarms-creation --follow

# Deletion Lambda logs
aws logs tail /aws/lambda/rds-autoalarms-deletion --follow

# Refresh Lambda logs
aws logs tail /aws/lambda/rds-autoalarms-refresh --follow
```

### X-Ray Traces

```bash
# View traces in AWS Console
https://console.aws.amazon.com/xray/home

# Or via CLI
aws xray get-trace-summaries \
  --start-time $(date -u -d '1 hour ago' +%s) \
  --end-time $(date -u +%s)
```

## 🔍 Troubleshooting

### Alarms Not Created

1. **Check EventBridge rule:**
   ```bash
   aws events list-rules --name-prefix rds-
   aws events list-targets-by-rule --rule rds-instance-creation-event
   ```

2. **Check Lambda logs:**
   ```bash
   aws logs filter-log-events \
     --log-group-name /aws/lambda/rds-autoalarms-creation \
     --start-time $(date -u -d '1 hour ago' +%s)000 \
     --filter-pattern "ERROR"
   ```

3. **Verify IAM permissions:**
   ```bash
   aws iam get-role --role-name rds-autoalarms-lambda-role
   aws iam list-attached-role-policies --role-name rds-autoalarms-lambda-role
   ```

### LocalStack Tests Failing

1. **Check LocalStack health:**
   ```bash
   curl http://localhost:4566/_localstack/health | jq
   ```

2. **View LocalStack logs:**
   ```bash
   docker-compose logs -f localstack
   ```

3. **Restart LocalStack:**
   ```bash
   docker-compose down
   docker-compose up -d
   sleep 10
   ./tests/run_tests.sh
   ```

## 🎯 Testing Different RDS Engines

### MySQL

```bash
aws lambda invoke \
  --function-name rds-autoalarms-creation \
  --payload '{"resource_type":"instance","identifier":"mysql-db"}' \
  response.json
```

Expected alarms: Base + ReplicaLag + BinLogDiskUsage

### PostgreSQL

```bash
aws lambda invoke \
  --function-name rds-autoalarms-creation \
  --payload '{"resource_type":"instance","identifier":"postgres-db"}' \
  response.json
```

Expected alarms: Base + ReplicaLag + MaximumUsedTransactionIDs

### Aurora MySQL Cluster

```bash
aws lambda invoke \
  --function-name rds-autoalarms-creation \
  --payload '{"resource_type":"cluster","identifier":"aurora-cluster"}' \
  response.json
```

Expected alarms: Cluster-level (Aurora-specific) + Instance-level (for each member)

## 📈 Performance Testing

### Test with Multiple Instances

```bash
# Create 10 test instances
for i in {1..10}; do
  aws rds create-db-instance \
    --db-instance-identifier test-db-$i \
    --db-instance-class db.t3.micro \
    --engine mysql \
    --master-username admin \
    --master-user-password MyPassword123 \
    --allocated-storage 20 &
done
wait

# Trigger refresh Lambda
aws lambda invoke \
  --function-name rds-autoalarms-refresh \
  --payload '{"refresh_type":"all"}' \
  response.json

# Check execution time and throttling
cat response.json | jq
```

## 🛠 Advanced Usage

### Manual Refresh for Single Resource

```bash
# Refresh specific instance
aws lambda invoke \
  --function-name rds-autoalarms-refresh \
  --payload '{
    "refresh_type": "instances"
  }' \
  response.json

# Refresh specific cluster
aws lambda invoke \
  --function-name rds-autoalarms-refresh \
  --payload '{
    "refresh_type": "clusters"
  }' \
  response.json
```

### Delete Alarms for Deleted Resource

```bash
# If RDS resource was deleted but alarms remain
aws lambda invoke \
  --function-name rds-autoalarms-deletion \
  --payload '{
    "resource_type": "instance",
    "identifier": "old-database"
  }' \
  response.json
```

## 📚 Next Steps

1. ✅ Test locally with LocalStack
2. ✅ Deploy to Dev environment
3. ✅ Create test RDS resources
4. ✅ Verify alarms are created
5. ✅ Test deletion flow
6. ✅ Monitor for 1 week
7. ✅ Adjust thresholds if needed
8. ✅ Deploy to Prod environment

## 🤝 Support

- **Documentation**: See full [README.md](README.md)
- **Issues**: Check CloudWatch Logs first
- **Questions**: Contact Cloud Operations team
