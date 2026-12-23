variable "region" {
  description = "AWS region"
  type        = string
  default     = "eu-west-1"
}

variable "account_name" {
  description = "Friendly account name used to prefix alarm names. Empty means no prefix."
  type        = string
  default     = ""
}

variable "account_id_mapping" {
  description = "Map of AWS account IDs to friendly names."
  type        = map(string)
  default     = {}
}

variable "alarm_actions" {
  description = "ARNs to notify when an alarm enters the ALARM state (e.g. SNS topics)."
  type        = list(string)
  default     = []
}

variable "ok_actions" {
  description = "ARNs to notify when an alarm enters the OK state (e.g. SNS topics)."
  type        = list(string)
  default     = []
}

variable "kms_key_id" {
  description = "KMS key ARN for encryption. Null uses AWS-managed encryption."
  type        = string
  default     = null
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
    timeout       = 900 # 15 minutes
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
    timeout       = 600 # 10 minutes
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
    timeout             = 900 # 15 minutes
    memory_size         = 256
    schedule_expression = "cron(0 12 ? * SUN *)" # Every Sunday at noon UTC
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
  description = "Default tags for this module."
  type        = map(string)
  default = {
    Project   = "AutoAlarms RDS"
    ManagedBy = "Terraform"
  }
}



variable "subnet_ids" {
  description = "Subnets to run the Lambda functions in. Leave empty to run outside a VPC."
  type        = list(string)
  default     = []
}

variable "security_group_ids" {
  description = "Security groups for the Lambda functions. Required when subnet_ids is set."
  type        = list(string)
  default     = []
}
