# Automated Event-Driven CloudWatch Dashboard for Amazon OpenSearch Service

## Problem Statement

CloudWatch Metrics Explorer lacks native "Automatic Dashboards" for OpenSearch Service (unlike EC2 or Lambda). This leads to high operational maintenance as domains are added or removed.

Additionally, the standard `FreeStorageSpace` metric is a raw value (megabytes). In a multi-domain dashboard, this is misleading: 10 GB free on a 20 GB domain is healthy, but 10 GB free on a 1 TB domain is critical.

**Solution:** An event-driven Lambda that dynamically rebuilds a CloudWatch Dashboard using Metric Math to display storage as a percentage.

---

## 1. Architecture: Event Flow

```
OpenSearch API (CreateDomain, DeleteDomain, UpdateDomainConfig)
         │
         │ CloudTrail logs API call
         ▼
EventBridge Rule (pattern: aws.es via CloudTrail)
         │
         │ Trigger
         ▼
Lambda Function (Python 3.12)
  1. list_domain_names() → all domains
  2. describe_domain_config() → storage config per domain
  3. Calculate total_storage_mb = VolumeSize × InstanceCount × 1024
  4. Generate dashboard JSON with Metric Math widgets
  5. put_dashboard() → CloudWatch
         │
         ▼
CloudWatch Dashboard (auto-updated)
```

**Two triggers:**
- **Lifecycle rule:** On-demand via CloudTrail events (CreateDomain, DeleteDomain, UpdateDomainConfig)
- **Scheduled rule:** Hourly convergence safety net (accounts for CloudTrail delays)

**Full Refresh pattern:** Lambda doesn't parse the event — it rebuilds the entire dashboard from scratch every time. This ensures eventual consistency and eliminates state drift.

---

## 2. Dashboard Layout: Metric-Centric

Widgets are organized **by metric** (not by domain). Each widget shows all domains on one chart.

```
┌─────────────────────────────────────┐
│ Total Free Storage % (all domains)  │  ← Full width, 1min period
├─────────────────────────────────────┤
│ Min Free Storage % (per node)       │  ← Full width
├──────────────────┬──────────────────┤
│ CPU Utilization  │ JVM Memory       │  ← 2 per row
├──────────────────┼──────────────────┤
│ Search Rate      │ Indexing Rate    │
└──────────────────┴──────────────────┘
```

**Storage Metric Math:**
```python
total_storage_mb = volume_size_gb * instance_count * 1024
free_pct = f"(FreeStorageSpace[Sum] / {total_storage_mb}) * 100"
```

**Thresholds (fill below):**
- 25% free = Warning
- 15% free = Critical

---

## 3. Widget Inventory

**34 widgets total** (2 storage + 32 metrics), each showing all domains:

| Category | Widgets |
|----------|---------|
| Storage | Total Free %, Min Free % (per node) |
| Cluster | Status (green/yellow/red), Nodes |
| CPU/Memory | CPU, JVM, MasterCPU, MasterJVM |
| HTTP | 2xx, 4xx, 5xx |
| Performance | SearchRate, IndexingRate, SearchLatency, IndexingLatency |
| Thread Pools | WriteQueue, SearchQueue, WriteRejected, SearchRejected |
| Documents | ElasticsearchRequests, SearchableDocuments, DeletedDocuments |
| IOPS | ReadIOPS, WriteIOPS |
| Throughput | ReadThroughput, WriteThroughput |
| Throttling | ThroughputThrottle, IopsThrottle |
| MicroBurst | Read/Write IOPS MicroBursting, Read/Write Throughput MicroBursting |

---

## 4. Planned Improvements

New percentage-based composite widgets to be added alongside existing raw metrics:

| Widget | Formula | Source |
|--------|---------|--------|
| TotalIOPSUsed | `(ReadIOPS + WriteIOPS) / allocated_iops × 100` | EBS config |
| TotalThroughputUsed | `(ReadThroughput + WriteThroughput) / allocated_throughput × 100` | EBS config |
| TotalMicroBurstIOPS | `(Read + Write IOPSMicroBursting) / allocated_iops × 100` | EBS config |
| TotalMicroBurstThroughput | `(Read + Write ThroughputMicroBursting) / allocated_throughput × 100` | EBS config |
| ThreadSearchUsed | `ThreadpoolSearchQueue / ThreadpoolSearchThreads × 100` | CloudWatch |
| ThreadWriteUsed | `ThreadpoolWriteQueue / ThreadpoolWriteThreads × 100` | CloudWatch |

**Architecture:** Extend `domains.py` to extract `iops` and `throughput_mbps` from EBS options in domain config. New widget functions in `widgets.py` follow the same pattern as storage widgets.

---

## 5. IAM Policy (Least Privilege)

Defined in `infrastructure/lambda_role_policy.json`, loaded by Terraform via `file()`.

- `es:ListDomainNames`, `es:DescribeDomain`, `es:DescribeDomainConfig` — read-only domain discovery
- `cloudwatch:PutDashboard` — scoped to specific dashboard ARN
- `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents` — scoped to function log group

---

## 6. Infrastructure (Terraform)

All IaC lives in `infrastructure/`. Terraform >= 1.11 required (S3 native locking).

| File | Purpose |
|------|---------|
| `providers.tf` | AWS provider, required_version, default tags (ManagedBy: AutoAlarms) |
| `variables.tf` | All inputs: region, account_id, dashboard_name, timeouts, log_level, environment, autoalarms_version |
| `backend.tf` | Partial S3 backend (values from environment-specific .hcl files) |
| `iam.tf` | Lambda execution role + policy from `lambda_role_policy.json` |
| `lambda.tf` | Lambda function, archive_file packaging, CloudWatch log group |
| `eventbridge.tf` | Lifecycle + scheduled rules, targets, Lambda permissions |
| `alarms.tf` | 3 alarms: errors >= 1, throttles >= 1, duration > 50s |
| `outputs.tf` | Lambda ARN, dashboard URL, role ARN, rule ARNs |

### Environments

```bash
# Staging
terraform init -backend-config=environments/staging.backend.hcl
terraform apply -var-file=environments/staging.tfvars

# Production
terraform init -reconfigure -backend-config=environments/production.backend.hcl
terraform apply -var-file=environments/production.tfvars
```

State locking uses S3 native lockfile (`use_lockfile = true`). No DynamoDB needed.

---

## 7. Lambda Source (`src/`)

Split into 6 focused modules (no file exceeds ~100 lines):

| Module | Responsibility |
|--------|----------------|
| `config.py` | Env vars, grid constants, AWS clients (opensearch, cloudwatch), logger |
| `handler.py` | Lambda entry point — orchestrates discover → config → build → put |
| `domains.py` | `list_all_domains()`, `get_domain_configurations()` — OpenSearch API |
| `metrics.py` | METRICS list — all 32 metric definitions with name, title, stat, y_max |
| `widgets.py` | `create_total_free_storage_widget()`, `create_min_free_storage_widget()`, `create_metric_widget()` |
| `dashboard.py` | `build_dashboard()`, `create_empty_dashboard()`, `update_dashboard()` |

Log level is configurable via `LOG_LEVEL` environment variable (default: INFO).

---

## 8. Testing

### Unit Tests (`tests/unit/`)

28 tests using pytest + moto mocks. No AWS calls. Runs in < 1 second.

| File | Coverage |
|------|----------|
| `test_config.py` | Env var defaults, overrides, grid constants |
| `test_domains.py` | Domain listing, config extraction, invalid domain skip, API error handling |
| `test_widgets.py` | Storage widget structure, Sum/Min stats, metric math, 25%/15% thresholds |
| `test_dashboard.py` | Widget count, storage widgets first, 2-column layout, put_dashboard |
| `test_handler.py` | Happy path, no-domains path, error returns 500 |

### Integration Tests (`tests/integration/`)

5 tests using LocalStack Community for CloudWatch + moto mock for ES (Community edition lacks `describe_domain_config`).

| Test | Validates |
|------|-----------|
| `test_handler_creates_dashboard` | Handler returns 200, correct domain count |
| `test_dashboard_readable_from_cloudwatch` | Dashboard persisted and readable via get_dashboard |
| `test_dashboard_contains_storage_widget` | Storage Used % widget present in persisted dashboard |
| `test_dashboard_has_six_widgets` | Exactly 6 widgets for one domain |
| `test_storage_math_uses_correct_total` | Metric math expression contains correct MB value |

**Run locally:**
```bash
# Unit tests (no dependencies)
.venv/bin/python -m pytest AWS/Opensearch/MetricDashboards/tests/unit/ -v

# Integration tests (requires LocalStack)
cd AWS/Opensearch/MetricDashboards && docker compose up -d
.venv/bin/python -m pytest tests/integration/ -v
docker compose down
```

---

## 9. CI/CD Pipeline (GitHub Actions)

### `ci.yml` — on PR + push to main (when src/tests change)
- **lint** — ruff check + format
- **unit-tests** — pytest against tests/unit/
- **integration-tests** — pytest against tests/integration/ with LocalStack service container

### `terraform-validate.yml` — on PR (when .tf files change)
- `terraform fmt -check`
- `terraform init -backend=false`
- `terraform validate`

### `deploy.yml` — on PR + push to main (when infra/src change)
- **plan** — on PR, posts plan output as PR comment
- **deploy-staging** — on merge to main, auto-applies with staging backend + tfvars
- **deploy-production** — after staging succeeds, requires manual approval via GitHub environment protection rules

**GitHub setup required:**
- Create `staging` and `production` environments
- Add `AWS_ROLE_ARN` variable to each (OIDC auth)
- Add required reviewers on `production` environment

---

## 10. File Structure

```
AutoAlarms/
├── .github/workflows/
│   ├── ci.yml                           # Lint + unit + integration tests
│   ├── terraform-validate.yml           # fmt + validate
│   └── deploy.yml                       # Plan, staging deploy, gated production
├── .gitignore
├── CLAUDE.md                            # Project preferences
├── TODO.md                              # Task tracking
├── es-dashboard.json                    # Existing manual dashboard (reference)
├── docs/
│   └── ARCHITECTURE.md                  # This document
└── AWS/Opensearch/MetricDashboards/
    ├── docker-compose.yml               # LocalStack for integration tests
    ├── infrastructure/                  # All IaC (Terraform)
    │   ├── providers.tf
    │   ├── variables.tf
    │   ├── backend.tf
    │   ├── iam.tf
    │   ├── lambda.tf
    │   ├── eventbridge.tf
    │   ├── alarms.tf
    │   ├── outputs.tf
    │   ├── lambda_role_policy.json
    │   ├── eventbridge_rule.json
    │   └── environments/
    │       ├── staging.backend.hcl
    │       ├── staging.tfvars
    │       ├── production.backend.hcl
    │       └── production.tfvars
    ├── src/
    │   ├── config.py
    │   ├── handler.py
    │   ├── domains.py
    │   ├── widgets.py
    │   ├── dashboard.py
    │   └── requirements.txt
    └── tests/
        ├── requirements-dev.txt
        ├── test_event.json
        ├── unit/
        │   ├── conftest.py
        │   ├── test_config.py
        │   ├── test_domains.py
        │   ├── test_widgets.py
        │   ├── test_dashboard.py
        │   └── test_handler.py
        └── integration/
            ├── conftest.py
            └── test_end_to_end.py
```

---

## 11. Key Gotchas

- **CloudTrail delay:** Events can take 5-15 minutes. Hourly scheduled rule mitigates.
- **API throttling:** `describe_domain_config` has ~10 TPS burst. Not a concern at < 50 domains.
- **Dashboard size limit:** ~100KB JSON. Fine at 19 domains, reconsider at 100+.
- **Baked constants:** Storage total is baked into metric math. UpdateDomainConfig triggers recalculation.
- **Multi-AZ:** InstanceCount includes replicas. Storage calculation is correct.
- **FreeStorageSpace units:** Megabytes in CloudWatch (not bytes). Code handles this correctly.

---

## 12. What Not to Build

- **Incremental update logic** — not needed at 19 domains
- **Cross-region support** — until required
- **DynamoDB caching** — premature optimization
- **DynamoDB for state locking** — S3 native locking (Terraform >= 1.11)
- **Shell deploy scripts** — Terraform + GitHub Actions handles deployment
