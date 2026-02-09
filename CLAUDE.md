# AutoAlarms

Automated Event-Driven CloudWatch Dashboards for Amazon OpenSearch Service.

For architecture and design decisions, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
For task tracking, see [TODO.md](TODO.md).

## Project Preferences

### Small, Focused Changes
- No file should exceed ~100 lines. Split into modules.
- One function per concern. Prefer many small files over few large ones.
- Each commit should be a single logical change.

### Git
- Do NOT add "Co-Authored-By: Claude" to commit messages.

### Infrastructure as Code
- **Terraform only** — no CloudFormation, no shell deploy scripts.
- Modular .tf files: one resource concern per file.
- IAM policies use `templatefile()` with `.json.tpl` files — never hardcode ARNs, never inline with `jsonencode`.
- S3 native locking (`use_lockfile = true`) — no DynamoDB. Requires Terraform >= 1.11.
- Environment-specific configs via `environments/*.backend.hcl` and `environments/*.tfvars`.
- `autoalarms_version` and `environment` are tracked as Terraform variables and applied as AWS resource tags.
- Product line tag: `ManagedBy = "AutoAlarms"`.

### CI/CD and Testing
- Project structure must support a GitOps pipeline:
  - Unit tests (pytest, moto/mocks)
  - Integration tests (LocalStack Community)
  - Staging deployment (real AWS, non-prod)
  - Production deployment (real AWS, gated)
- Test and source directories mirror each other.

### Testing Details
- **Unit tests:** pytest + moto. No AWS calls. 22 tests.
- **Integration tests:** Hybrid approach — moto mocks for ES (LocalStack Community lacks `describe_domain_config`), real LocalStack for CloudWatch (put/get dashboard). 5 tests.
- Run unit tests: `.venv/bin/python -m pytest AWS/Opensearch/MetricDashboards/tests/unit/ -v`
- Run integration tests: `cd AWS/Opensearch/MetricDashboards && docker compose up -d` then `.venv/bin/python -m pytest tests/integration/ -v`

### Virtual Environment
- **Location:** `.venv/` (project root)
- Created with `uv venv .venv`
- Install deps: `uv pip install --python .venv/bin/python -r AWS/Opensearch/MetricDashboards/src/requirements.txt -r AWS/Opensearch/MetricDashboards/tests/requirements-dev.txt`

### Key Technical Decisions
- **Full Refresh pattern** — Lambda rebuilds entire dashboard on every invocation (not incremental).
- **FreeStorageSpace is in megabytes** in CloudWatch (not bytes). `total_storage_mb = volume_size_gb * instance_count * 1024`.
- **Storage thresholds:** 75% used = warning (25% free remaining), 85% used = critical (15% free remaining).
- **6 widgets per domain:** Storage %, CPU, JVM, Search Latency, Indexing Latency, Cluster Status.
- **LOG_LEVEL** configurable via environment variable (default INFO).
- Lambda handler entry point: `handler.lambda_handler`.

### Folder Structure
```
.venv/                    # Python virtual environment (uv)
.github/workflows/        # CI/CD (ci.yml, terraform-validate.yml, deploy.yml)
AWS/Opensearch/MetricDashboards/
  docker-compose.yml      # LocalStack for integration tests
  infrastructure/         # All IaC (Terraform .tf + .json.tpl templates)
    environments/         # Per-environment backend.hcl and .tfvars
  src/                    # Lambda source (config, handler, domains, widgets, dashboard)
  tests/
    unit/                 # pytest + moto (no AWS calls)
    integration/          # LocalStack Community (CloudWatch) + moto (ES)
    requirements-dev.txt  # Test dependencies (pytest, moto, ruff)
```
