# AutoAlarms

Automated Event-Driven CloudWatch Dashboards for Amazon OpenSearch Service.

For architecture and design decisions, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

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
- Use variables.tf / outputs.tf / terraform.tfvars conventions.

### CI/CD and Testing
- Project structure must support a GitOps pipeline:
  - Unit tests (pytest, moto/mocks)
  - Integration tests (LocalStack)
  - Staging deployment (real AWS, non-prod)
  - Production deployment (real AWS, gated)
- Test and source directories mirror each other.

### Virtual Environment
- **Location:** `.venv/` (project root)
- Created with `uv venv .venv`
- Activate: `source .venv/bin/activate`
- Install deps: `uv pip install --python .venv/bin/python -r AWS/Opensearch/MetricDashboards/src/requirements.txt -r AWS/Opensearch/MetricDashboards/tests/requirements-dev.txt`
- Run tests: `.venv/bin/python -m pytest AWS/Opensearch/MetricDashboards/tests/unit/`

### Folder Structure
```
.venv/                    # Python virtual environment (uv)
AWS/Opensearch/MetricDashboards/
  infrastructure/         # All IaC (Terraform .tf files + policy JSON)
  src/                    # Lambda source (small modules)
  tests/
    unit/                 # Fast, no AWS calls
    integration/          # LocalStack-backed
    requirements-dev.txt  # Test dependencies
```
