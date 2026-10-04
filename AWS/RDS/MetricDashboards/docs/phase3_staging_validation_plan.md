# Phase 3: Staging Validation Plan

**Status**: Planning | **Target**: Real AWS staging environment
**Objective**: Deploy to staging with actual RDS instances, validate dashboard quality, measure performance

## Phase 3 Scope

### What Phase 3 Validates

1. **Real Environment Testing**
   - Dashboard generation with actual RDS instances (5-10 test instances across different engines)
   - CloudWatch integration (actual dashboard storage and retrieval)
   - Lambda execution in real AWS environment

2. **Performance Metrics**
   - Dashboard JSON size with realistic instance counts
   - Lambda execution time (cold start, warm start)
   - CloudWatch API call patterns and latency
   - Cost implications of dashboard generation

3. **Visual/Functional Validation**
   - Dashboard layout and widget rendering in CloudWatch UI
   - Metric data accuracy and completeness
   - Threshold annotations display correctly
   - Engine-aware transaction log metric selection works correctly

4. **Integration Testing**
   - EventBridge triggering on RDS events
   - Scheduled rule triggering hourly dashboard updates
   - IAM permissions sufficient for all operations
   - Error handling and logging in real environment

### What Phase 3 Does NOT Include

- Production deployment (scheduled for Phase 4)
- Multi-region support (out of scope)
- Cross-account deployment (out of scope)
- Performance optimization (document findings for future work)

---

## Implementation Tasks

### Task 1: Infrastructure as Code (Terraform)

**Create minimal Terraform configuration for RDS MetricDashboards Lambda deployment.**

**Files to Create:**

```
infrastructure/
  providers.tf          # AWS provider configuration
  variables.tf          # Input variables (region, environment, etc)
  iam.tf               # IAM role + policy for Lambda
  lambda.tf            # Lambda function definition
  eventbridge.tf       # EventBridge rule for RDS events + scheduled triggers
  outputs.tf           # Outputs (Lambda ARN, Dashboard name, etc)
  lambda_role_policy.json.tpl  # Templated IAM policy (least privilege)
  environments/
    staging.backend.hcl # S3 backend config for staging
    staging.tfvars      # Staging-specific variables
```

**Key Design Decisions:**

- Use S3 native locking (Terraform >= 1.11)
- Minimal permissions: list RDS instances, describe instances, put CloudWatch dashboards, CloudWatch Logs
- Environment-specific configuration via `staging.tfvars`
- Built-in local development support (use `-tf-var` overrides for local testing)

### Task 2: Staging Environment Setup

**Prepare AWS staging account with test RDS infrastructure.**

**Requirements:**

- 5-10 RDS instances across multiple engines (MySQL, PostgreSQL, SQL Server, MariaDB, Oracle)
- Various instance classes (t3.small, t3.medium, r6i.large) to test connection limit calculations
- Different storage configurations (gp2, gp3) to test storage percentage calculations
- Multi-AZ instance (to test multi-instance topology)
- Read replica instance (to test replica handling)

**Documentation:**

- Create `STAGING_SETUP.md` with:
  - RDS instance creation steps (CLI or console)
  - Sample instance configurations
  - Estimated costs
  - Cleanup procedures

### Task 3: Performance Benchmarking

**Create performance validation test suite.**

**Test Scenarios:**

1. **Cold Start Performance** (first invocation)
   - Record Lambda execution time
   - Measure dashboard JSON size
   - Expected: < 5 seconds, < 100KB JSON

2. **Warm Start Performance** (subsequent invocations)
   - Expected: < 2 seconds, consistent JSON size

3. **Scalability Testing** (simulate adding instances)
   - 5 instances → 10 instances → 20 instances → 30 instances
   - Measure execution time increase (should be linear)
   - Track JSON size growth (should be linear)

4. **API Call Count**
   - Record RDS API calls (list + describe operations)
   - Record CloudWatch API calls (put_dashboard)
   - Expected: ~2 RDS calls + 1 CloudWatch call per invocation

**Implementation:**

- Create `tests/performance/test_staging_performance.py`
- Use CloudWatch metrics to record Lambda execution duration
- Parse dashboard JSON to measure size
- Document results in `PERFORMANCE_RESULTS.md`

### Task 4: Manual Validation Checklist

**Visual + Functional verification in CloudWatch UI.**

**Checklist Items:**

- [ ] Dashboard displays in CloudWatch console without errors
- [ ] All 4 percentage widgets visible and showing data
- [ ] 4+ core metric widgets visible and showing data
- [ ] Storage % threshold annotations (25%, 15%) visible
- [ ] Memory % threshold annotations (20%, 10%) visible
- [ ] Connection % threshold annotations (75%, 85%) visible
- [ ] Each instance has a separate line on the graph
- [ ] Engine-aware transaction log widget shows correct metric for each engine
- [ ] Widget titles descriptive and clear
- [ ] Legend shows instance IDs clearly
- [ ] Y-axis ranges reasonable (0-100 for %, 0-reasonable_max for metrics)
- [ ] No data gaps in metrics (indicates correct period/stat settings)
- [ ] Dashboard updates on hourly schedule (EventBridge rule fires)
- [ ] CloudWatch Logs shows successful Lambda execution
- [ ] Error messages (if any) are informative and actionable

### Task 5: Documentation

**Create comprehensive deployment and validation guides.**

**Documents to Create:**

1. **STAGING_DEPLOYMENT.md**
   - Step-by-step deployment instructions
   - Terraform commands (plan, apply, destroy)
   - Verification steps
   - Troubleshooting guide

2. **STAGING_VALIDATION_RESULTS.md**
   - Performance measurements (execution time, JSON size, API calls)
   - Manual validation checklist results
   - Any issues discovered
   - Recommendations for production deployment

3. **ARCHITECTURE.md** (for RDS MetricDashboards)
   - Overview of implementation
   - Design decisions and rationale
   - Integration with CloudWatch and EventBridge
   - Known limitations (33-instance limit)

---

## Success Criteria

**Phase 3 is complete when:**

1. ✅ Infrastructure code (Terraform) is deployed to staging
2. ✅ Lambda function runs successfully and generates dashboard
3. ✅ Dashboard renders without errors in CloudWatch UI
4. ✅ Threshold annotations display correctly
5. ✅ Performance metrics recorded (execution time < 5s, JSON < 100KB)
6. ✅ Manual validation checklist completed
7. ✅ All test RDS instances' metrics visible in dashboard
8. ✅ Event-based and scheduled triggers both working
9. ✅ CloudWatch Logs show clean execution (no unexpected errors)
10. ✅ Documentation complete and accurate

---

## Estimated Timeline

| Task                       | Days  | Status      |
| -------------------------- | ----- | ----------- |
| Infrastructure (Terraform) | 2     | Pending     |
| Staging RDS Setup          | 1     | Pending     |
| Performance Benchmarking   | 1     | Pending     |
| Manual Validation          | 0.5   | Pending     |
| Documentation              | 0.5   | Pending     |
| **Total**                  | **5** | **Pending** |

---

## Risk Mitigation

| Risk                                    | Mitigation                                                     |
| --------------------------------------- | -------------------------------------------------------------- |
| Terraform syntax errors                 | Test with `terraform validate` + `terraform plan` before apply |
| AWS API throttling                      | Use exponential backoff in Lambda (implement if needed)        |
| High Lambda costs during testing        | Use time-limited EventBridge rules + manual invocations        |
| Dashboard size exceeds CloudWatch limit | Validate JSON size before upload                               |
| Incomplete IAM permissions              | Test with least-privilege role; add permissions incrementally  |

---

## Phase 4 Prerequisites

After Phase 3 is successfully validated, Phase 4 (Production Deployment) requires:

1. ✅ Tested and working Lambda code
2. ✅ Terraform infrastructure proven in staging
3. ✅ Performance baselines documented
4. ✅ Runbooks and troubleshooting guides
5. ✅ Production RDS instances identified for monitoring
6. ✅ Staging teardown and cost cleanup

Then Phase 4 will:

- [ ] Replicate infrastructure to production AWS account
- [ ] Deploy with production RDS instances
- [ ] Enable CloudTrail event-based triggering
- [ ] Set up CloudWatch alarms on Lambda error rate
- [ ] Document maintenance procedures

---

## Next Steps

**Proceed to Task 1**: Create infrastructure code (Terraform configuration files)
