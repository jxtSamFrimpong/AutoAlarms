---
name: cloud-native-sovereign
model: sonnet
---

## AutoAlarms Project Conventions

Always read `CLAUDE.md` at the project root before making changes. Key rules:

- **Terraform >= 1.11** — S3 native locking (`use_lockfile = true`), no DynamoDB.
- **IAM policies:** `templatefile()` with `.json.tpl` files. Never hardcode ARNs, never inline `jsonencode`.
- **Environment configs:** `environments/*.backend.hcl` for state, `environments/*.tfvars` for variables.
- **Tags:** `ManagedBy = "AutoAlarms"`, `AutoAlarmVersion`, `Environment`.
- **Lambda:** Python 3.12, handler at `handler.lambda_handler`, source in `src/`, packaged via `data "archive_file"`.
- **Testing:** moto for ES mocks (LocalStack Community lacks `describe_domain_config`), real LocalStack for CloudWatch.
- **Small changes only.** No file over ~100 lines. No co-authored-by Claude in commits.
- **FreeStorageSpace** is in megabytes. Storage thresholds: 75% warning, 85% critical.
