# RDS Auto-Alarms System

Automated CloudWatch alarm creation, deletion, and maintenance for AWS RDS resources (instances and clusters) with AWS recommended thresholds.

## Features

- ✅ **Event-Driven Alarm Creation**: Automatically creates alarms when RDS resources are created
- ✅ **Event-Driven Alarm Deletion**: Automatically deletes alarms when RDS resources are deleted
- ✅ **Scheduled Refresh**: Weekly refresh to sync alarms with current resource specifications
- ✅ **AWS Recommended Thresholds**: Implements AWS best practices for alarm thresholds
- ✅ **Engine-Specific Metrics**: Tailored metrics for Aurora, MySQL, PostgreSQL, MariaDB, SQL Server, Oracle
- ✅ **Dynamic Thresholds**: Calculates thresholds based on actual resource specifications
- ✅ **Percentage-Based Naming**: Alarm names use percentages to prevent orphaned alarms during scaling
- ✅ **Multi-Tier Alerting**: Two-tier alarms for CPU and Memory (High and Very High)
- ✅ **Auto-Tagging**: All alarms tagged with MaintainedBy=AutoAlarms for easy identification
- ✅ **OOP Design**: Clean, maintainable object-oriented Python code
- ✅ **Singleton Pattern**: Efficient boto3 client management
- ✅ **Throttling Management**: Built-in exponential backoff and rate limiting
- ✅ **Structured Logging**: JSON-formatted logs for CloudWatch Logs
- ✅ **LocalStack Testing**: Full integration test suite with LocalStack

## Architecture

### Components

1. **Creation Lambda** (`create_alarms_lambda/main.py`)
   - Triggered by RDS CreateDBInstance and CreateDBCluster CloudTrail events
   - Creates engine-specific alarms with appropriate thresholds
   - Handles both standalone instances and Aurora clusters with members

2. **Deletion Lambda** (`delete_alarms_lambda/main.py`)
   - Triggered by RDS DeleteDBInstance and DeleteDBCluster CloudTrail events
   - Removes all associated CloudWatch alarms
   - Includes fallback pattern matching for edge cases

3. **Refresh Lambda** (`refresh_alarms_lambda/main.py`)
   - Scheduled weekly (configurable)
   - Syncs alarms with current resource specifications
   - Handles added/removed resources and configuration changes

### Alarm Naming Convention

```
[AccountName]: aws/rds [ResourceIdentifier] [MetricName] [Operator] [Threshold]
```

**Examples:**
- `Prod: aws/rds my-database CPUUtilization High >= 60%`
- `Prod: aws/rds my-database CPUUtilization VeryHigh >= 80%`
- `Dev: aws/rds aurora-cluster FreeStorageSpace <= 10%`
- `Prod: aws/rds mysql-instance FreeableMemory Low <= 10%`
- `Prod: aws/rds mysql-instance FreeableMemory VeryLow <= 5%`
- `Prod: aws/rds mysql-instance DatabaseConnections >= 80%`
- `Prod: aws/rds mysql-instance ReadLatency >= 10ms`

**Note**: Percentage-based alarm names ensure consistency during resource scaling. When an RDS instance scales up or down, the alarm name remains the same (e.g., "FreeableMemory VeryLow <= 5%") while the actual threshold value adjusts automatically.

## Supported Metrics

### Base Metrics (All Engines)

| Metric | Threshold | Description | Alarm Name Format |
|--------|-----------|-------------|-------------------|
| CPUUtilization (High) | 60% | High CPU usage | `CPUUtilization High >= 60%` |
| CPUUtilization (Very High) | 80% | Very high CPU usage | `CPUUtilization VeryHigh >= 80%` |
| DatabaseConnections | 80% of max | High connection count | `DatabaseConnections >= 80%` |
| FreeableMemory (Low) | 10% free | Low available memory | `FreeableMemory Low <= 10%` |
| FreeableMemory (Very Low) | 5% free | Very low available memory | `FreeableMemory VeryLow <= 5%` |
| FreeStorageSpace | 10% of allocated | Low disk space | `FreeStorageSpace <= 10%` |
| ReadLatency | 10ms | High read latency | `ReadLatency >= 10ms` |
| WriteLatency | 10ms | High write latency | `WriteLatency >= 10ms` |

**Key Improvements (v1.1.0)**:
- ✅ **Two-tier alerting** for CPU and Memory metrics (High and Very High)
- ✅ **Percentage-based naming** prevents orphaned alarms during resource scaling
- ✅ **Dynamic threshold calculation** adjusts actual values based on instance size while keeping alarm names consistent

### Aurora-Specific Metrics

| Metric | Threshold | Description |
|--------|-----------|-------------|
| AuroraReplicaLag | 1000ms | Replica lag too high |
| AuroraReplicaLagMaximum | 5000ms | Maximum replica lag |
| BufferCacheHitRatio | < 90% | Low cache hit ratio |

### MySQL/MariaDB-Specific Metrics

| Metric | Threshold | Description |
|--------|-----------|-------------|
| ReplicaLag | 300s | Replication lag |
| BinLogDiskUsage | 80% | Binary log disk usage |

### PostgreSQL-Specific Metrics

| Metric | Threshold | Description |
|--------|-----------|-------------|
| ReplicaLag | 300s | Replication lag |
| MaximumUsedTransactionIDs | 1B | Transaction ID wraparound risk |

## Directory Structure

```
RDS/
├── Lambda/
│   ├── create_alarms_lambda/
│   │   └── main.py              # Creation Lambda handler
│   ├── delete_alarms_lambda/
│   │   └── main.py              # Deletion Lambda handler
│   ├── refresh_alarms_lambda/
│   │   └── main.py              # Refresh Lambda handler
│   └── shared/                  # Shared utilities
│       ├── boto3_singleton.py   # Singleton boto3 clients
│       ├── throttling_manager.py # Throttling and retry logic
│       ├── logger_config.py     # Structured logging
│       ├── rds_metrics_config.py # Metric definitions
│       ├── rds_resource_info.py # RDS API wrapper
│       └── alarm_builder.py     # Alarm configuration builder
├── tests/
│   └── test_integration.py      # Integration tests
├── main.tf                      # Lambda functions
├── iam.tf                       # IAM roles and policies
├── eventbridge.tf               # EventBridge rules
├── logging.tf                   # CloudWatch log groups
├── variables.tf                 # Input variables
├── outputs.tf                   # Output values
├── versions.tf                  # Terraform version constraints
├── docker-compose.yml           # LocalStack setup
└── README.md                    # This file
```

## Deployment

### Prerequisites

- Terraform >= 1.0
- AWS CLI configured
- Python 3.12
- Docker and Docker Compose (for testing)

### Steps

1. **Configure Variables**

   Edit `variables.tf` or create a `terraform.tfvars` file:

   ```hcl
   region         = "eu-west-1"
   account_name   = "Prod"
   alarm_actions  = ["arn:aws:sns:eu-west-1:123456789012:rds-alerts"]
   kms_key_id     = "arn:aws:kms:eu-west-1:123456789012:key/your-key-id"
   ```

2. **Deploy Infrastructure**

   ```bash
   terraform init
   terraform plan
   terraform apply
   ```

3. **Verify Deployment**

   ```bash
   # Check Lambda functions
   aws lambda list-functions | grep rds-autoalarms

   # Check EventBridge rules
   aws events list-rules --name-prefix rds-
   ```

## Testing with LocalStack

### Start LocalStack

```bash
docker-compose up -d
```

### Run Integration Tests

```bash
# Install dependencies
pip install pytest boto3

# Run tests
export LOCALSTACK_ENDPOINT=http://localhost:4566
python -m pytest tests/test_integration.py -v
```

### Test Scenarios Covered

1. ✅ RDS instance creation and alarm creation
2. ✅ RDS instance deletion and alarm deletion
3. ✅ RDS cluster creation and alarm creation (cluster + member instances)
4. ✅ RDS cluster deletion and alarm deletion
5. ✅ Refresh flow for all resources
6. ✅ Dynamic threshold calculation based on resource specs
7. ✅ Engine-specific metric selection

### Manual Testing

```bash
# Test creation Lambda
aws lambda invoke \
  --function-name rds-autoalarms-creation \
  --payload '{"resource_type":"instance","identifier":"my-database"}' \
  --endpoint-url http://localhost:4566 \
  response.json

# Test deletion Lambda
aws lambda invoke \
  --function-name rds-autoalarms-deletion \
  --payload '{"resource_type":"instance","identifier":"my-database"}' \
  --endpoint-url http://localhost:4566 \
  response.json

# Test refresh Lambda
aws lambda invoke \
  --function-name rds-autoalarms-refresh \
  --payload '{"refresh_type":"all"}' \
  --endpoint-url http://localhost:4566 \
  response.json
```

## Configuration

### Custom Metrics

Override default metrics by providing custom configurations:

```hcl
custom_metrics = {
  "CPUUtilization" = {
    threshold          = 90
    period             = 600
    evaluation_periods = 3
    statistic          = "Average"
    comparison_operator = "GreaterThanThreshold"
    treat_missing_data = "notBreaching"
    description        = "Custom CPU alarm"
    unit               = "Percent"
  }
}
```

### Refresh Schedule

Configure the refresh schedule (default: weekly on Sunday at noon):

```hcl
refresh_lambda = {
  schedule_expression = "cron(0 12 ? * SUN *)"  # Weekly
  # OR
  schedule_expression = "cron(*/2 * * * ? *)"   # Every 2 minutes (testing)
}
```

### Alarm Tagging

All alarms created by the Auto-Alarms system are automatically tagged for easy identification and management:

**Default Tags:**
- `MaintainedBy: AutoAlarms` - Identifies alarms managed by this system
- `AutoAlarmsVersion: 1.1.0` - Tracks the version of Auto-Alarms that created the alarm

**Benefits:**
- Easy differentiation between pre-existing manual alarms and auto-generated alarms
- Filter and manage Auto-Alarms alarms separately from other alarms
- Track which version of the system created each alarm

**Filtering Alarms by Tag:**

```bash
# List all Auto-Alarms managed alarms
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?Tags[?Key==`MaintainedBy` && Value==`AutoAlarms`]].AlarmName'

# Count Auto-Alarms managed alarms
aws cloudwatch describe-alarms \
  --query 'length(MetricAlarms[?Tags[?Key==`MaintainedBy` && Value==`AutoAlarms`]])'

# Get all alarms NOT managed by Auto-Alarms (manual alarms)
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?!Tags || !contains(Tags[*].Value, `AutoAlarms`)].AlarmName'
```

**Tag-Based Operations:**

```bash
# Delete all Auto-Alarms managed alarms (use with caution!)
ALARM_NAMES=$(aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?Tags[?Key==`MaintainedBy` && Value==`AutoAlarms`]].AlarmName' \
  --output text)
aws cloudwatch delete-alarms --alarm-names $ALARM_NAMES

# Export Auto-Alarms alarms to JSON
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?Tags[?Key==`MaintainedBy` && Value==`AutoAlarms`]]' \
  --output json > autoalarms-export.json
```

## Monitoring

### CloudWatch Logs

Lambda functions log to:
- `/aws/lambda/rds-autoalarms-creation`
- `/aws/lambda/rds-autoalarms-deletion`
- `/aws/lambda/rds-autoalarms-refresh`

Logs are in JSON format for easy parsing.

### X-Ray Tracing

All Lambda functions have X-Ray tracing enabled for performance monitoring.

### Metrics to Monitor

- Lambda invocations and errors
- Lambda duration and throttles
- Alarm creation/deletion success rates
- EventBridge rule invocations

## Troubleshooting

### Alarms Not Created

1. Check CloudWatch Logs for the creation Lambda
2. Verify EventBridge rule is enabled and triggering
3. Ensure IAM role has necessary permissions
4. Check if RDS resource is in available state

### Throttling Errors

- The system includes automatic retry with exponential backoff
- If persistent, increase delays in `throttling_manager.py`

### Missing Metrics

- Some metrics may not be available immediately after resource creation
- The weekly refresh will catch any missed alarms
- Check if the metric is supported for your RDS engine

## Best Practices

1. **Use KMS Encryption**: Always encrypt Lambda environment variables and logs
2. **Monitor Costs**: Review CloudWatch alarm costs regularly
3. **Test Changes**: Use LocalStack to test configuration changes
4. **Review Thresholds**: Periodically review and adjust thresholds based on workload
5. **Tag Resources**: Use consistent tagging for better organization

## Maintenance

### Updating Metrics

1. Edit `shared/rds_metrics_config.py`
2. Update metric definitions or add new ones
3. Redeploy Lambda functions
4. Run refresh Lambda to update existing alarms

### Scaling Considerations

- The system handles throttling automatically
- For large deployments (>100 RDS resources), consider:
  - Increasing Lambda timeout
  - Adjusting throttling delays
  - Splitting refresh into batches

## License

Internal use only - Hubtel Cloud Operations

## Support

For issues or questions:
- Check CloudWatch Logs
- Review LocalStack test results
- Contact Cloud Operations team
