# Staging Validation Results

**Date**: [YYYY-MM-DD]
**Tested By**: [Your Name]
**Environment**: staging (eu-west-1)
**RDS Instances**: [Number]

---

## Deployment Status

### Terraform Deployment

- [ ] `terraform init` successful
- [ ] `terraform plan` shows expected resources
- [ ] `terraform apply` completed without errors
- [ ] All outputs retrieved successfully

**Issues**: [None / List any issues]

---

## Infrastructure Verification

### Lambda Function

- [ ] Lambda function created: `rds-dashboard-updater`
- [ ] Runtime: Python 3.12
- [ ] Timeout: 60 seconds
- [ ] Memory: 256 MB
- [ ] Environment variables set correctly:
  - [ ] `AWS_REGION=eu-west-1`
  - [ ] `DASHBOARD_NAME=RDS-AutoDashboard-Staging`
  - [ ] `ACCOUNT_ID=482004427340`
  - [ ] `LOG_LEVEL=INFO`
  - [ ] `METRIC_PERIOD=300`

**Issues**: [None / List any issues]

### IAM Role & Policy

- [ ] IAM role created: `rds-dashboard-updater-role`
- [ ] IAM policy includes:
  - [ ] `rds:DescribeDBInstances` (for instance discovery)
  - [ ] `cloudwatch:PutDashboard` (for dashboard creation)
  - [ ] `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`
- [ ] Resource ARNs properly scoped (no wildcards except where necessary)

**Issues**: [None / List any issues]

### EventBridge Rules

- [ ] Lifecycle rule enabled: `rds-dashboard-updater-lifecycle`
  - [ ] Triggers on RDS events: CreateDBInstance, DeleteDBInstance, ModifyDBInstance
  - [ ] Lambda permission attached

- [ ] Scheduled rule enabled: `rds-dashboard-updater-scheduled`
  - [ ] Cron: `cron(0 * * * ? *)` (hourly)
  - [ ] Lambda permission attached

**Issues**: [None / List any issues]

### CloudWatch Log Group

- [ ] Log group created: `/aws/lambda/rds-dashboard-updater`
- [ ] Retention: 7 days
- [ ] Logs visible and searchable

**Issues**: [None / List any issues]

---

## Lambda Execution Testing

### Manual Invocation

```bash
aws lambda invoke \
  --function-name rds-dashboard-updater \
  --region eu-west-1 \
  response.json
```

- [ ] Invocation successful (exit code 0)
- [ ] Response status: 200
- [ ] Response payload contains dashboard name

**Response**:

```json
[Paste actual response here]
```

**Issues**: [None / List any issues]

### CloudWatch Logs Inspection

```bash
aws logs tail /aws/lambda/rds-dashboard-updater --region eu-west-1 --follow
```

- [ ] Log entries show successful execution
- [ ] Instance discovery logged: "Found N instances"
- [ ] Dashboard build logged: "Building dashboard with N instances"
- [ ] Dashboard update logged: "Dashboard updated successfully"
- [ ] No ERROR or WARNING logs (except expected warnings)

**Sample logs**:

```
[Paste relevant log entries]
```

**Issues**: [None / List any issues]

---

## Dashboard Validation

### Dashboard Creation

- [ ] Dashboard created in CloudWatch
- [ ] Dashboard name matches: `RDS-AutoDashboard-Staging`
- [ ] Dashboard accessible via URL:
  ```
  https://eu-west-1.console.aws.amazon.com/cloudwatch/home?region=eu-west-1#dashboards:name=RDS-AutoDashboard-Staging
  ```
- [ ] No loading errors or timeout

**Issues**: [None / List any issues]

### Widget Presence

- [ ] **Free Storage Space %** widget visible
  - [ ] Shows data for all instances
  - [ ] Y-axis range: 0-100%
  - [ ] Threshold annotations visible (25%, 15%)

- [ ] **Freeable Memory %** widget visible
  - [ ] Shows data for all instances
  - [ ] Y-axis range: 0-100%
  - [ ] Threshold annotations visible (20%, 10%)

- [ ] **Database Connection Usage %** widget visible
  - [ ] Shows data for all instances
  - [ ] Y-axis range: 0-100%
  - [ ] Threshold annotations visible (75%, 85%)

- [ ] **Transaction Log / Write Activity %** widget visible
  - [ ] Shows data for all instances
  - [ ] Engine-aware metric selection working:
    - [ ] MySQL/MariaDB: BinLogDiskUsage
    - [ ] SQL Server: TransactionLogDiskUsage
    - [ ] PostgreSQL/Oracle: WriteIOPS (proxy)

- [ ] **Metric widgets** visible (CPU, IOPS, throughput, etc.)
  - [ ] Number of widgets: ≥ 4
  - [ ] All instances represented on each metric

**Issues**: [None / List any issues]

### Data Quality

- [ ] All metric graphs show data points (no empty graphs)
- [ ] Data updates on metric period (every 5 minutes by default)
- [ ] No gaps or sparse data patterns
- [ ] All instances have distinct lines/colors on shared metrics
- [ ] Legend shows instance IDs clearly

**Issues**: [None / List any issues]

---

## Performance Measurements

### Lambda Execution Time

**Cold Start** (first invocation):

- Duration: **\_** ms
- Expected: < 5000 ms
- Status: ✅ PASS / ❌ FAIL

**Warm Start** (subsequent invocations):

- Duration: **\_** ms
- Expected: < 2000 ms
- Status: ✅ PASS / ❌ FAIL

**Average** (multiple runs):

- Duration: **\_** ms
- Status: ✅ PASS / ❌ FAIL

**Issues**: [None / List any issues]

### Dashboard JSON Size

- Size: **\_** KB
- Expected: < 100 KB
- Status: ✅ PASS / ❌ FAIL

```bash
# Retrieve dashboard to measure size
aws cloudwatch get-dashboard \
  --dashboard-name RDS-AutoDashboard-Staging \
  --region eu-west-1 | jq .DashboardBody | wc -c
```

**Issues**: [None / List any issues]

### API Call Count

- RDS API calls: **\_** (expected: 1 describe-db-instances)
- CloudWatch API calls: **\_** (expected: 1 put-dashboard)
- Status: ✅ PASS / ❌ FAIL

**Issues**: [None / List any issues]

---

## Engine-Specific Validation

### MySQL/MariaDB Instances

- [ ] test-mysql-small: Connection limit calculated correctly
  - Expected: ~64 connections (4 GB / 67 MB per connection)
  - Can verify by checking CloudWatch expression in dashboard

- [ ] test-mysql-medium: Storage % calculation correct
  - Expected: ~52 GB / (50 GB allocated) = ~104% (exceeds physical, likely due to system overhead)
  - Or: 20 GB / (50 GB allocated) = 40% (depends on actual usage)

- [ ] test-mysql-replica: Appears in dashboard
  - [ ] Read replica metrics visible
  - [ ] Replication lag shown (if applicable)

### PostgreSQL Instances

- [ ] test-postgres-small: Connection limit calculated
  - Expected: ~420 connections (4 GB / 9.5 MB per connection)

- [ ] test-postgres-large: Appears correctly
  - Instance class: r6i.large (96 GB memory)
  - Expected connection limit: ~5000 (capped)

### SQL Server Instance

- [ ] test-sqlserver-small: TransactionLogDiskUsage metric working
  - [ ] Widget shows SQL Server-specific metric
  - [ ] Engine identification working

### Oracle Instance

- [ ] test-oracle-small: WriteIOPS proxy working
  - [ ] Widget shows WriteIOPS instead of direct log metric
  - [ ] Connection limit: 300 (16 vCPU × 150)

### Multi-AZ & Replica Topology

- [ ] test-mysql-medium (Multi-AZ) shows single dashboard entry
  - [ ] Metrics not duplicated for standby
  - [ ] Connection limit reflects primary instance config

- [ ] test-mysql-replica shows as separate instance
  - [ ] Separate metrics from primary
  - [ ] Can identify as read replica (if implemented)

**Issues**: [None / List any issues]

---

## EventBridge Trigger Testing

### Lifecycle Trigger Test

Create a new RDS instance:

```bash
aws rds create-db-instance \
  --db-instance-identifier test-new-instance \
  --db-instance-class db.t3.small \
  --engine postgres \
  --allocated-storage 20 \
  --skip-final-snapshot \
  --region eu-west-1
```

- [ ] Lambda invoked automatically (check logs)
- [ ] New instance appears in dashboard within 1 minute
- [ ] Logs show: "Found N instances" (incremented)

**Time to update**: **\_** seconds

### Scheduled Trigger Test

- [ ] Hourly rule fires at top of hour
- [ ] Lambda invokes automatically
- [ ] Check logs for scheduled invocation:
  ```bash
  aws logs tail /aws/lambda/rds-dashboard-updater --region eu-west-1 | grep "Scheduled"
  ```

**Status**: ✅ PASS / ❌ FAIL

**Issues**: [None / List any issues]

---

## Error Handling Validation

### Test 1: Zero Instances

Delete all test instances (for a moment):

- [ ] Lambda handles gracefully (no crash)
- [ ] Dashboard updates to "No RDS instances found"
- [ ] Logs show informative message

**Issues**: [None / List any issues]

### Test 2: Instance Count Exceeds Limit

Attempt to force >33 instances (if possible):

- [ ] Dashboard creation fails with `ValueError`
- [ ] Error message is clear: "Too many RDS instances (N). Maximum supported: 33"
- [ ] No partial/corrupted dashboard created

**Issues**: [None / List any issues]

### Test 3: CloudWatch API Failure

This requires network manipulation (advanced testing):

- [ ] Lambda handles API errors gracefully
- [ ] Error message logged (not silent failures)
- [ ] Logs include retry information

**Status**: [Skipped / PASS / FAIL]

---

## Integration Checklist

- [ ] CloudTrail logging enabled (for event-based triggers)
- [ ] Logs retention policy appropriate (7 days)
- [ ] All infrastructure components tagged with `ManagedBy=AutoAlarms`
- [ ] Deletion protection enabled on critical resources
- [ ] IAM policy follows least-privilege principle

**Issues**: [None / List any issues]

---

## Overall Assessment

### Readiness for Production

**Status**: ✅ READY / ⚠️ CONDITIONAL / ❌ NOT READY

**Summary**: [Brief assessment of readiness]

### Recommended Improvements

1. [Improvement 1]
2. [Improvement 2]
3. [Improvement 3]

### Known Limitations

1. Maximum 33 RDS instances per dashboard (CloudWatch Metric Math limit)
2. Metric period fixed at 300 seconds (5 minutes) by default
3. Engine-aware transaction log metric selection is basic (no custom thresholds)

---

## Sign-Off

**Validated By**: [Name]
**Date**: [YYYY-MM-DD]
**Overall Status**: ✅ PASS / ⚠️ PASS WITH CAVEATS / ❌ FAIL

**Comments**:

```
[Add any additional observations or recommendations]
```

---

## Next Steps for Production (Phase 4)

- [ ] Address any issues from staging
- [ ] Create production Terraform configuration (prod.backend.hcl, prod.tfvars)
- [ ] Set up production RDS instances for monitoring
- [ ] Deploy infrastructure to production
- [ ] Enable CloudTrail event-based triggering
- [ ] Set up monitoring and alerting
- [ ] Document runbooks and maintenance procedures
