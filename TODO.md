# AutoAlarms — Remaining Tasks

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
