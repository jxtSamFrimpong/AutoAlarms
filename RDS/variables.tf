variable "region" {
  description = "AWS region"
  type        = string
  default     = "eu-west-1"
}

variable "account_name" {
  description = "Account name for alarm naming (Dev, Prod, etc.)"
  type        = string
  default     = "Dev"
}

variable "account_id_mapping" {
  description = "Map of AWS account IDs to friendly names"
  type        = map(string)
  default = {
    "364122415369" = "Dev"
    "482004427340" = "Prod"
  }
}

variable "alarm_actions" {
  description = "List of SNS topic ARNs for alarm actions"
  type        = list(string)
  default     = ["arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"]
}

variable "ok_actions" {
  description = "List of SNS topic ARNs for OK actions"
  type        = list(string)
  default     = ["arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"]
}

variable "kms_key_id" {
  description = "KMS key ARN for encryption"
  type        = string
  default     = "arn:aws:kms:eu-west-1:364122415369:key/mrk-33ea2c6dc908483a9aeb2d23ee5fe90c"
}

variable "log_group_retention_days" {
  description = "CloudWatch log group retention in days"
  type        = number
  default     = 7
}

variable "creation_lambda" {
  description = "Configuration for creation Lambda function"
  type = object({
    function_name = string
    handler       = string
    runtime       = string
    timeout       = number
    memory_size   = number
  })
  default = {
    function_name = "rds-autoalarms-creation"
    handler       = "main.lambda_handler"
    runtime       = "python3.12"
    timeout       = 900  # 15 minutes
    memory_size   = 256
  }
}

variable "delete_lambda" {
  description = "Configuration for deletion Lambda function"
  type = object({
    function_name = string
    handler       = string
    runtime       = string
    timeout       = number
    memory_size   = number
  })
  default = {
    function_name = "rds-autoalarms-deletion"
    handler       = "main.lambda_handler"
    runtime       = "python3.12"
    timeout       = 600  # 10 minutes
    memory_size   = 128
  }
}

variable "refresh_lambda" {
  description = "Configuration for refresh Lambda function"
  type = object({
    function_name       = string
    handler             = string
    runtime             = string
    timeout             = number
    memory_size         = number
    schedule_expression = string
  })
  default = {
    function_name       = "rds-autoalarms-refresh"
    handler             = "main.lambda_handler"
    runtime             = "python3.12"
    timeout             = 900  # 15 minutes
    memory_size         = 256
    schedule_expression = "cron(0 12 ? * SUN *)"  # Every Sunday at noon UTC
    # For testing: "cron(*/2 * * * ? *)" # Every 2 minutes
  }
}

variable "enable_free_storage_low_alarm" {
  description = "Enable FreeStorageSpace Low alarm (fires when free storage <= 30%)"
  type        = bool
  default     = false
}

variable "enable_free_storage_very_low_alarm" {
  description = "Enable FreeStorageSpace VeryLow alarm (fires when free storage <= 20%)"
  type        = bool
  default     = false
}

variable "custom_metrics" {
  description = "Custom metric configurations to override defaults (JSON)"
  type        = map(any)
  default     = {}
}

variable "default_tags" {
  description = "Default tags to apply to all resources"
  type        = map(string)
  default = {
    Environment     = "Production"
    Project         = "RDS Auto Alarms"
    ProductCategory = "Core Infrastructure"
    ProductTeam     = "Cloud Operations"
    ManagedBy       = "Terraform"
    Name            = "RDS Auto Alarms"
  }
}

variable "lambda_s3_key" {
  description = "S3 key for Lambda deployment package"
  type        = string
  default     = "Prod-Ireland-rds-autoalarms.zip"
}

variable "vpc_id" {
  description = "VPC ID for Lambda functions"
  type        = string
  default     = "vpc-0f39431442f719372"
}

variable "subnets" {
  description = "List of subnet IDs for Lambda functions"
  type        = list(string)
  default     = ["subnet-071939e7ade77d85f", "subnet-0d8b6db68c7998d1f", "subnet-02142e19c3e210e42"]
}
