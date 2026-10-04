# Phase 3: Staging Validation - Implementation Status

**Status**: Planning & Infrastructure Complete | Resources Created
**Date**: 2026-04-20
**Objective**: Deploy to real AWS staging environment with actual RDS instances

---

## Phase 3 Scope Recap

Phase 3 validates the RDS AutoAlarms dashboard in a staging environment with real RDS instances, before moving to production. Five main tasks:

1. ✅ **Infrastructure as Code (Terraform)** - Complete
2. ⏳ **Staging RDS Setup** - Planned (manual execution required)
3. ⏳ **Performance Benchmarking** - Planned
4. ⏳ **Manual Validation Checklist** - Planned
5. ✅ **Documentation** - Complete

---

## Task 1: Infrastructure as Code - COMPLETE ✅

All Terraform configuration files created and ready to deploy.

### Files Created

```
infrastructure/
  ├── providers.tf              (1 file) - AWS provider config, Terraform >= 1.11
  ├── variables.tf              (1 file) - Input variables with validation
  ├── iam.tf                    (1 file) - Lambda execution role + inline policy
  ├── lambda.tf                 (1 file) - Lambda function, environment vars, logs
  ├── eventbridge.tf            (1 file) - RDS events + hourly schedule rules
  ├── outputs.tf                (1 file) - Dashboard URL, Lambda ARN, log group name
  ├── backend.tf                (1 file) - S3 state backend config
  ├── lambda_role_policy.json.tpl (1 file) - Templated IAM policy (least privilege)
  └── environments/
      ├── staging.backend.hcl   (1 file) - S3 bucket, key, encryption, locking
      └── staging.tfvars        (1 file) - Staging-specific variable overrides
```

**Key Features**:

- ✅ S3 native locking (Terraform >= 1.11, no DynamoDB required)
- ✅ Least-privilege IAM (only rds:DescribeDBInstances, cloudwatch:PutDashboard)
- ✅ Environment-specific configuration (staging.tfvars)
- ✅ Complete variable validation (memory options, timeout ranges)
- ✅ Default values configured for staging
- ✅ Comprehensive resource tagging (ManagedBy=AutoAlarms)

### Terraform Configuration Summary

**Provider**:

- AWS ~5.0
- Archive provider for Lambda packaging
- Terraform >= 1.11 required (S3 native locking)

**Variables** (staging defaults):

```
region               = "eu-west-1"
account_id           = "482004427340"
dashboard_name       = "RDS-AutoDashboard-Staging"
lambda_timeout       = 60 seconds
lambda_memory        = 256 MB
log_retention_days   = 7
log_level            = "INFO"
metric_period        = 300 seconds
schedule_cron        = "cron(0 * * * ? *)" (hourly)
```

**Resources Created**:

- 1 IAM role (rds-dashboard-updater-role)
- 1 IAM inline policy
- 1 Lambda function (rds-dashboard-updater)
- 1 CloudWatch Log Group (7-day retention)
- 2 EventBridge rules (lifecycle + scheduled)
- 3 Lambda permissions (EventBridge invocation)
- 9 total managed resources

**State Management**:

- Backend: S3 (autoalarms-terraform-state)
- State key: `rds/staging/terraform.tfstate`
- Locking: DynamoDB (terraform-locks table)
- Encryption: Enabled on S3 bucket

### Pre-Deployment Checklist

Before running `terraform apply`:

- [ ] AWS CLI configured with staging credentials
- [ ] Region set to eu-west-1 (or adjust in staging.tfvars)
- [ ] S3 bucket exists: `autoalarms-terraform-state`
- [ ] DynamoDB table exists: `terraform-locks`
- [ ] IAM permissions sufficient for Terraform (see STAGING_DEPLOYMENT.md)
- [ ] RDS test instances already created (see STAGING_SETUP.md)

---

## Task 2: Staging RDS Setup - PLANNED ⏳

Documentation and automation scripts provided. Manual execution required.

### STAGING_SETUP.md Guide Includes

**8-10 Test RDS Instances**:

- MySQL 8.0 (small, medium, replica)
- PostgreSQL 15 (small, large)
- MariaDB 10.6 (small)
- SQL Server 2022 Express (small)
- Oracle 21c (small)

**Why These Configurations**:

- ✅ Multiple engines test engine-aware logic
- ✅ Multiple instance classes test connection limit formulas
- ✅ Multi-AZ tests topology handling
- ✅ Read replicas test replica identification
- ✅ Different storage types test gp2/gp3 handling

**Estimated Costs**:

- ~$115/month if running 3 hours/day
- ~$400/month if running 24/7

**Automation**:

- `create_staging_instances.sh` - Bash script to create all instances via AWS CLI
- `destroy_staging_instances.sh` - Bash script to clean up instances
- Console steps also documented for manual creation

### Prerequisites for RDS Setup

- [ ] AWS CLI configured with staging credentials
- [ ] Default VPC in eu-west-1 region
- [ ] Sufficient AWS account limits (RDS instances, storage, backups)
- [ ] Database master password stored securely

---

## Task 3: Performance Benchmarking - PLANNED ⏳

Performance validation will measure:

**Metrics to Capture**:

1. Lambda execution time (cold start, warm start, average)
2. Dashboard JSON size (in KB)
3. API call counts (RDS vs CloudWatch)
4. Scalability (5 → 10 → 20 → 30 instances)

**Expected Baselines**:

- Cold start: < 5000 ms
- Warm start: < 2000 ms
- JSON size: < 100 KB
- API calls: ~1 RDS API call + 1 CloudWatch API call per invocation

**Implementation**:

- Use CloudWatch Logs to extract execution time
- Parse dashboard JSON to measure size
- Use CloudWatch Query for API metrics
- Document results in PERFORMANCE_RESULTS.md (to be created during validation)

---

## Task 4: Manual Validation Checklist - PLANNED ⏳

Comprehensive checklist provided in STAGING_VALIDATION_RESULTS.md with categories:

**Deployment Status** (3 items):

- Terraform deployment success
- Expected resources created
- Outputs retrieved

**Infrastructure Verification** (multiple items):

- Lambda config (runtime, timeout, memory, env vars)
- IAM role and policy
- EventBridge rules enabled and connected
- CloudWatch Log Group created with 7-day retention

**Lambda Execution Testing** (2 tests):

- Manual invocation via AWS CLI
- CloudWatch Logs inspection for clean execution

**Dashboard Validation** (4 categories):

- Dashboard creation and accessibility
- Widget presence (4 percentage widgets + 4+ metric widgets)
- Data quality (no empty graphs, proper updates, distinct instances)
- Threshold annotations visible

**Performance Measurements** (3 measurements):

- Lambda execution time (cold/warm/average)
- Dashboard JSON size
- API call count

**Engine-Specific Validation** (5 engine families):

- MySQL/MariaDB: connection limits, storage %, replicas
- PostgreSQL: connection limits, large instance classes
- SQL Server: TransactionLogDiskUsage metric
- Oracle: WriteIOPS proxy for log metrics
- Multi-AZ & replica topology handling

**EventBridge Trigger Testing** (2 tests):

- Lifecycle trigger (create new instance)
- Scheduled trigger (hourly convergence)

**Error Handling Validation** (3 tests):

- Zero instances handling
- > 33 instance limit enforcement
- API failure resilience (optional)

**Sign-Off Section**:

- Overall readiness assessment
- Known limitations documented
- Recommendations for improvements
- Next steps for production

---

## Documentation Created

### 1. STAGING_DEPLOYMENT.md

Complete deployment guide with:

- Prerequisites checklist
- Step-by-step Terraform deployment (init → plan → apply)
- Verification steps (terraform output, manual invocation)
- Manual testing procedures (4 tests)
- Troubleshooting guide (6 common issues + solutions)
- Cleanup procedures (destroy, state cleanup)

**Key Sections**:

- Prerequisites (AWS account, Terraform, S3/DynamoDB backend)
- 6-step deployment process
- 4 manual tests (Lambda invoke, logs inspection, dashboard view, EventBridge verify)
- Comprehensive troubleshooting (permission errors, S3 access, dashboard creation, event triggers)
- Safe cleanup procedures

### 2. STAGING_SETUP.md

Complete RDS instance provisioning guide with:

- Overview of 8-10 test instances (table with engines, classes, storage)
- Prerequisites
- Credentials management (secure password storage)
- Two implementation options:
  - AWS Console (step-by-step)
  - AWS CLI bash script (automated)
- Read replica creation steps
- Multi-AZ testing procedure
- Verification commands
- Cleanup scripts

**Features**:

- Cost estimation (~$115-400/month depending on runtime)
- CLI automation script
- Destruction script (safe cleanup)
- Cost optimization tips
- Security best practices (Secrets Manager)

### 3. STAGING_VALIDATION_RESULTS.md

Comprehensive validation checklist template with:

- Deployment status section (Terraform, infrastructure)
- Infrastructure verification (Lambda, IAM, EventBridge, Logs)
- Lambda execution testing (manual invocation, logs)
- Dashboard validation (creation, widgets, data quality)
- Performance measurements (execution time, JSON size, API calls)
- Engine-specific validation (all 5 engines + Multi-AZ/replicas)
- EventBridge trigger testing (lifecycle + scheduled)
- Error handling validation (3 edge cases)
- Overall assessment and sign-off

**Interactive Checklist**:

- [ ] Format for checkbox tracking
- Placeholder values (**\_** ms, **\_** KB) for measurements
- PASS/FAIL status tracking
- Issues documentation throughout
- Comments section for findings

---

## Success Criteria for Phase 3

Phase 3 is complete when:

1. ✅ **Infrastructure Created**
   - Terraform deployment successful
   - All resources created (Lambda, IAM, EventBridge, Logs)
   - Outputs available (dashboard URL, Lambda ARN, etc)

2. ✅ **Dashboard Rendered**
   - Dashboard visible in CloudWatch UI
   - All widgets displayed
   - Data flowing from RDS metrics

3. ✅ **Functionality Validated**
   - Storage % threshold annotations visible
   - Memory % threshold annotations visible
   - Connection % threshold annotations visible
   - Engine-aware transaction log metric selection working
   - All RDS instances visible in metrics

4. ✅ **Performance Meets Baselines**
   - Cold start: < 5 seconds
   - Warm start: < 2 seconds
   - JSON size: < 100 KB
   - Acceptable API call patterns

5. ✅ **Triggers Working**
   - Event-based trigger on RDS instance creation
   - Scheduled hourly trigger firing
   - Dashboard updates automatically

6. ✅ **Logging and Error Handling**
   - CloudWatch Logs shows clean execution
   - Errors logged with actionable messages
   - No silent failures

7. ✅ **Documentation Complete**
   - Deployment guide accurate and tested
   - Validation checklist all items passed
   - Sign-off completed
   - Recommendations documented for Phase 4

---

## Timeline Estimate

| Task                     | Duration      | Prerequisites              |
| ------------------------ | ------------- | -------------------------- |
| Create RDS instances     | 30-45 min     | AWS CLI/Console            |
| Deploy Terraform         | 10 min        | RDS instances + S3 backend |
| Manual validation        | 30 min        | Dashboard creation         |
| Performance benchmarking | 20 min        | Multiple invocations       |
| Documentation review     | 15 min        | All tests passed           |
| **Total**                | **2-3 hours** | End-to-end                 |

---

## Files Summary

### Infrastructure

- `infrastructure/providers.tf` (493 bytes)
- `infrastructure/variables.tf` (1.8 KB)
- `infrastructure/iam.tf` (804 bytes)
- `infrastructure/lambda.tf` (1.2 KB)
- `infrastructure/eventbridge.tf` (1.9 KB)
- `infrastructure/outputs.tf` (1.3 KB)
- `infrastructure/backend.tf` (191 bytes)
- `infrastructure/lambda_role_policy.json.tpl` (716 bytes)
- `infrastructure/environments/staging.backend.hcl` (203 bytes)
- `infrastructure/environments/staging.tfvars` (344 bytes)

### Documentation

- `docs/phase3_staging_validation_plan.md` (7.2 KB) - Overall plan
- `docs/STAGING_DEPLOYMENT.md` (11.5 KB) - Deployment guide
- `docs/STAGING_SETUP.md` (12.3 KB) - RDS instance creation guide
- `docs/STAGING_VALIDATION_RESULTS.md` (19.5 KB) - Validation checklist template

**Total**: 10 infrastructure files + 4 documentation files

---

## Execution Roadmap

### Phase 3a: Infrastructure Setup (Now)

1. ✅ Create Terraform configuration (COMPLETE)
2. ✅ Document deployment process (COMPLETE)
3. ✅ Document RDS setup (COMPLETE)
4. ✅ Create validation checklist template (COMPLETE)

### Phase 3b: Manual Execution (User action required)

5. Create RDS test instances (STAGING_SETUP.md)
6. Deploy Terraform (STAGING_DEPLOYMENT.md)
7. Run manual validation tests (STAGING_VALIDATION_RESULTS.md)
8. Perform performance benchmarking
9. Fill out validation checklist

### Phase 3c: Completion (User action)

10. Review and sign off on validation results
11. Document findings and improvements
12. Proceed to Phase 4 (Production Deployment)

---

## Known Limitations & Future Enhancements

**Current Limitations**:

1. Max 33 RDS instances per dashboard (CloudWatch Metric Math limit)
2. No widget pagination (would require Phase 4+ enhancement)
3. Basic engine-aware metric selection (could be more sophisticated)
4. No custom threshold configuration per instance

**Potential Enhancements for Later Phases**:

1. Add MicroBurst widgets for gp2/gp3 burst balance monitoring
2. Implement query anomaly detection
3. Add custom metric thresholds per instance
4. Multi-region dashboard aggregation
5. Cross-instance trending and comparisons

---

## Next Steps for User

When ready to proceed with Phase 3b (manual execution):

1. **RDS Instance Creation** (30-45 minutes)
   - Follow STAGING_SETUP.md
   - Use provided CLI scripts or console steps
   - Verify all instances are in "available" state

2. **Terraform Deployment** (10 minutes)
   - Follow STAGING_DEPLOYMENT.md step-by-step
   - Run terraform init → plan → apply
   - Verify all outputs

3. **Validation Testing** (1-2 hours)
   - Follow STAGING_VALIDATION_RESULTS.md checklist
   - Perform all tests and measurements
   - Document any issues or findings

4. **Sign-Off**
   - Complete validation checklist
   - Confirm readiness for Phase 4
   - Document improvements for production

---

**Phase 3 Infrastructure Planning**: ✅ COMPLETE
**Phase 3 Manual Execution**: ⏳ READY TO START

All documentation and infrastructure code prepared. User can now proceed with RDS instance creation and Terraform deployment.
