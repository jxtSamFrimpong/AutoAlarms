# OpenSearch MetricDashboards - Infrastructure Module

Event-driven CloudWatch dashboard automation for OpenSearch domains. Deploys a Lambda function that automatically discovers OpenSearch domains and builds/updates a CloudWatch metrics dashboard, triggered by domain lifecycle events and an hourly schedule.

## Using as a Module

Since the `provider` and `backend` blocks are commented out in this module, consumers must supply their own.

### Required Terraform & Provider Versions

Add the following to your `versions.tf` (or `providers.tf`):

```hcl
terraform {

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}
```

### Provider Configuration

Configure the AWS provider with default tags to maintain consistent resource tagging:

```hcl
provider "aws" {
  region = "<your-region>"   # e.g. eu-west-1, eu-north-1

  default_tags {
    tags = {
      Application      = "OpenSearch-Dashboard-Automation"
      ManagedBy        = "AutoAlarms"
      Environment      = "<your-environment>"    # e.g. staging, production
      AutoAlarmVersion = "<version>"             # e.g. 0.0.1
    }
  }
}
```

### Backend Configuration

This module uses an S3 backend. Configure your own backend, for example:

```hcl
terraform {
  backend "s3" {
    bucket       = "<your-state-bucket>"
    key          = "<your-state-key>/terraform.tfstate"
    region       = "<your-bucket-region>"
    use_lockfile = true
    encrypt      = true
  }
}
```

Or use a `-backend-config` file:

```bash
terraform init -backend-config=environments/<env>.backend.hcl
```

## Input Variables

| Variable | Type | Default | Description |
|---|---|---|---|
| `region` | `string` | `eu-west-1` | AWS region for resources |
| `account_id` | `string` | `111111111111` | AWS account ID for dashboard ARN scoping |
| `dashboard_name` | `string` | `OpenSearch-AutoDashboard` | Name of the CloudWatch dashboard |
| `lambda_timeout` | `number` | `60` | Lambda timeout in seconds (30-300) |
| `lambda_memory` | `number` | `256` | Lambda memory in MB (128, 256, 512, or 1024) |
| `schedule_cron` | `string` | `cron(0 * * * ? *)` | Hourly convergence schedule expression |
| `log_retention_days` | `number` | `7` | CloudWatch Logs retention in days |
| `log_level` | `string` | `INFO` | Lambda logging level (e.g. DEBUG, INFO) |
| `environment` | `string` | `dev` | Deployment environment |
| `autoalarms_version` | `string` | `0.0.1` | AutoAlarms product version tag |

**Required overrides** (no sensible global default):

- `account_id` - must match the target AWS account
- `region` - must match your provider region

### Example `terraform.tfvars`

```hcl
region             = "eu-north-1"
account_id         = "123456789012"
dashboard_name     = "OpenSearch-AutoDashboard-Staging"
lambda_timeout     = 60
lambda_memory      = 256
log_level          = "DEBUG"
environment        = "staging"
autoalarms_version = "0.0.1"
```

## Lambda Environment Variables

The Lambda function (`opensearch-dashboard-updater`) is configured with these environment variables, derived from the Terraform variables above:

| Env Variable | Source | Purpose |
|---|---|---|
| `DASHBOARD_NAME` | `var.dashboard_name` | CloudWatch dashboard to create/update |
| `ACCOUNT_ID` | `var.account_id` | AWS account ID for ARN scoping |
| `LOG_LEVEL` | `var.log_level` | Python logging level |

## Outputs

| Output | Description |
|---|---|
| `lambda_function_arn` | ARN of the Lambda function |
| `lambda_function_name` | Name of the Lambda function |
| `lambda_role_arn` | ARN of the Lambda execution role |
| `dashboard_url` | Direct URL to the CloudWatch dashboard |
| `lifecycle_rule_arn` | ARN of the EventBridge lifecycle rule |
| `scheduled_rule_arn` | ARN of the EventBridge scheduled rule |
| `error_alarm_arn` | ARN of the Lambda error alarm |
| `throttle_alarm_arn` | ARN of the Lambda throttle alarm |
| `duration_alarm_arn` | ARN of the Lambda duration alarm |

## Prerequisites

- **CloudTrail** must be enabled in the target account/region for EventBridge to capture OpenSearch domain lifecycle events (`CreateDomain`, `DeleteDomain`, `UpdateDomainConfig`).
- The **Lambda source code** is expected at `../src` relative to this directory (packaged automatically via the `archive` provider).

## Deployment

```bash
# Initialize with your backend config
terraform init -backend-config=environments/<env>.backend.hcl

# Preview changes
terraform plan -var-file=environments/<env>.tfvars

# Apply
terraform apply -var-file=environments/<env>.tfvars
```
