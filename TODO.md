# AutoAlarms — Task Tracking

## 1. Unit Tests
- [x] Add pytest + moto to dev dependencies (tests/requirements-dev.txt)
- [x] `tests/unit/test_config.py` — verify env var loading and defaults
- [x] `tests/unit/test_domains.py` — mock ES client, test list_all_domains and get_domain_configurations
- [x] `tests/unit/test_widgets.py` — test widget dict output, verify 75%/85% thresholds
- [x] `tests/unit/test_dashboard.py` — test build_dashboard layout, create_empty_dashboard, update_dashboard
- [x] `tests/unit/test_handler.py` — mock all dependencies, test orchestration and error paths
- [x] `tests/unit/conftest.py` — shared fixtures (sample domain configs, moto mocks)
- **22 tests passing** (0.46s)

## 2. .gitignore
- [x] Add `.gitignore` covering Terraform state, .terraform/, .venv/, lambda_package.zip, __pycache__, .pytest_cache

## 3. Integration Tests (LocalStack)
- [x] Docker Compose config for LocalStack Community (CloudWatch service)
- [x] `tests/integration/conftest.py` — hybrid: moto mock for ES (Community lacks describe_domain_config), real LocalStack for CloudWatch
- [x] `tests/integration/test_end_to_end.py` — 5 tests: handler flow, dashboard persistence, storage widget, widget count, metric math
- **27 total tests passing** (22 unit + 5 integration)

## 4. CI/CD Pipeline
- [x] `ci.yml` — ruff lint + format check, unit tests, integration tests (LocalStack service container)
- [x] `terraform-validate.yml` — terraform fmt -check + terraform validate (on PR when .tf files change)
- [x] `deploy.yml` — terraform plan on PR (posts to PR comment), apply staging on merge to main, gated production (requires manual approval)
- [x] Added ruff to dev dependencies
- **Requires:** GitHub environments `staging` and `production` configured with `AWS_ROLE_ARN` variable (OIDC)

## 5. Terraform Remote State
- [x] `backend.tf` — partial S3 backend config (values from -backend-config)
- [x] `environments/staging.backend.hcl` — S3 bucket + native S3 locking (no DynamoDB)
- [x] `environments/production.backend.hcl` — S3 bucket + native S3 locking (no DynamoDB)
- [x] `environments/staging.tfvars` — staging variables (DEBUG log level, -Staging dashboard name, environment, autoalarms_version)
- [x] `environments/production.tfvars` — production variables (INFO log level, environment, autoalarms_version)
- [x] `deploy.yml` updated to pass `-backend-config` and `-var-file` per environment
- [x] Terraform >= 1.11 for S3 native locking (`use_lockfile = true`)
- **Requires:** S3 buckets created before first `terraform init` (no DynamoDB needed)

## 6. Dashboard Improvements (In Progress)

### Phase 0: Validation (Blocking — Must Complete First)
- [x] **Verify Threadpool Metrics Exist**
  - Run CloudWatch query against staging environment to confirm `ThreadpoolSearchThreads` and `ThreadpoolWriteThreads` metrics exist
  - Document actual metric names if different
  - **Acceptance:** Query output showing metrics exist for at least one domain, or documented alternative approach
  - **Status:** VALIDATED - Both metrics confirmed to exist in AWS/ES namespace. See `docs/phase0_validation_research.md`

- [x] **Research EBS IOPS/Throughput Rules**
  - Document GP2, GP3, IO1, IO2 rules (IOPS/GB ratios, min/max, burst credits, throughput formulas)
  - Create decision table: given `volume_type` + `volume_size` + `iops` + `throughput`, determine allocated IOPS and throughput
  - Reference: AWS EBS documentation for each volume type
  - **Acceptance:** Documented rules with examples, ready for implementation in `domains.py`
  - **Status:** VALIDATED - All rules documented with formulas and examples. See `docs/phase0_validation_research.md`

- [x] **Write Tests First (TDD)**
  - Create `tests/unit/test_percentage_widget.py` with test cases for `create_percentage_widget()`:
    - Normal case (numerator/denominator with domains)
    - Zero denominator (should handle gracefully, not crash)
    - Empty domain list
    - Single domain
    - CloudWatch limit edge case (33 domains for multi-metric expressions)
  - Tests should FAIL initially (function doesn't exist yet)
  - **Status:** COMPLETED - 7 test cases written in `tests/unit/test_percentage_widget.py`

### Phase 1: Naive Model (Build the Skeleton)
- [x] **Create Generic Percentage Widget Function**
  - Implement `create_percentage_widget(title, numerator_metrics, denominator_metrics, domains, period=60)` in `widgets.py`
  - Return widget dict structure with metric math for percentage calculation
  - Handle division by zero: use CloudWatch `IF()` function to return 0 when denominator is 0
  - **Status:** COMPLETED - Function implemented with IF() zero-division handling, all validation tests pass

- [x] **Extend Domain Configuration for EBS Allocation**
  - Update `get_domain_configurations()` in `domains.py` to extract:
    - `volume_type` (GP2, GP3, IO1, IO2)
    - `volume_size`
    - `iops` (provisioned, if applicable)
    - `throughput` (provisioned, if applicable)
  - Apply EBS rules from Phase 0 Task 2 to calculate `allocated_iops` and `allocated_throughput`
  - **Status:** COMPLETED - calculate_ebs_allocation() implemented, all 4 volume types tested and validated

- [x] **Create Experimental Dashboard with New Widgets**
  - Create `build_experimental_dashboard()` in `dashboard.py` (do NOT modify production dashboard)
  - Use `create_percentage_widget()` to generate 6 new widgets:
    1. Thread Search Queue Usage %
    2. Thread Write Queue Usage %
    3. Total IOPS Used %
    4. Total Throughput Used %
    5-6. (MicroBurst widgets deferred - simpler approach validated first)
  - Update Total Free Storage % period to 1min
  - **Status:** COMPLETED - Experimental dashboard generates 6 percentage widgets with metric math
  - **Note:** Implemented specialized widget functions for IOPS/Throughput that sum Read+Write metrics
  - **CloudWatch Limit Warning:** 33-domain limit will be addressed in Phase 2 (Hardening)

### Phase 2: Hardening (Make It Reliable)
- [ ] **Handle CloudWatch Metric Math Limits**
  - Update `create_percentage_widget()` to check domain count
  - If `len(domains) > 33`, split into multiple widgets or warn user
  - Document limitation in widget title if split
  - **Acceptance:**
    - Test with 40 mock domains shows graceful handling (split or error message)
    - No silent failures in CloudWatch API calls

- [ ] **Period Consistency Across All Widgets**
  - Audit all widget creation calls to ensure consistent period (1min for high-resolution metrics)
  - Update existing widgets (Storage, JVM, Shards) if needed
  - **Acceptance:**
    - All widgets in experimental dashboard use same period (1min)
    - Unit test validates period parameter propagates correctly

- [ ] **Staging Validation**
  - Deploy experimental dashboard to staging environment
  - Manual verification: check all widgets render, data is reasonable, no errors in Lambda logs
  - Get user sign-off ("Validated" status)
  - **Acceptance:**
    - Experimental dashboard deployed to staging
    - User confirms: "Validated, ready for production integration"

### Phase 3: Production Integration (Expand After Validation)
- [ ] **Replace Production Dashboard Widgets**
  - Integrate validated experimental widgets into `build_dashboard()` (production function)
  - Remove old frame structure, replace with new percentage widgets
  - Keep Total Free Storage % (with updated 1min period)
  - **Acceptance:**
    - Production dashboard includes all 6 new widgets
    - Old experimental dashboard code removed
    - Staging re-deployed with production dashboard, user validates again

- [ ] **Update Tests for Production Dashboard**
  - Modify `tests/unit/test_dashboard.py` to validate new widget structure
  - Ensure `test_build_dashboard` checks for 6 new widgets
  - Integration test confirms CloudWatch API accepts dashboard payload
  - **Acceptance:**
    - All tests pass (unit + integration)
    - Test coverage remains >90% for `dashboard.py` and `widgets.py`

- [ ] **Production Deployment**
  - Merge to main, trigger production deployment via GitHub Actions
  - Monitor CloudWatch Logs for Lambda errors
  - Verify production dashboard updates successfully
  - **Acceptance:**
    - Production dashboard live with new widgets
    - No errors in Lambda execution logs
    - User confirms production is working as expected
