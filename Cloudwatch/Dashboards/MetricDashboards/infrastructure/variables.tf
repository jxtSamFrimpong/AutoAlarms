variable "region" {
  description = "AWS region for resources"
  type        = string
  default     = "eu-west-1"
}

variable "account_id" {
  description = "AWS account ID for dashboard ARN scoping. Defaults to the current account"
  type        = string
  default     = null
}

variable "dashboard_name" {
  description = "Name of the CloudWatch dashboard to manage"
  type        = string
  default     = "OpenSearch-AutoDashboard"
}

variable "lambda_timeout" {
  description = "Lambda timeout in seconds (sufficient for 100+ domains)"
  type        = number
  default     = 60
  validation {
    condition     = var.lambda_timeout >= 30 && var.lambda_timeout <= 300
    error_message = "Lambda timeout must be between 30 and 300 seconds."
  }
}

variable "lambda_memory" {
  description = "Lambda memory in MB"
  type        = number
  default     = 256
  validation {
    condition     = contains([128, 256, 512, 1024], var.lambda_memory)
    error_message = "Lambda memory must be 128, 256, 512, or 1024 MB."
  }
}

variable "schedule_cron" {
  description = "Hourly convergence safety net (accounts for CloudTrail delays)"
  type        = string
  default     = "cron(0 * * * ? *)"
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention in days"
  type        = number
  default     = 7
}

variable "log_level" {
  description = "Lambda logging level"
  type        = string
  default     = "INFO"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "autoalarms_version" {
  description = "AutoAlarms product version"
  type        = string
  default     = "0.0.1"
}

data "aws_caller_identity" "current" {}

locals {
  # coalesce() also skips empty strings
  account_id = coalesce(var.account_id, data.aws_caller_identity.current.account_id)

  tags = {
    Application      = var.dashboard_name
    ManagedBy        = "AutoAlarms"
    Environment      = var.environment
    AutoAlarmVersion = var.autoalarms_version
  }
}
