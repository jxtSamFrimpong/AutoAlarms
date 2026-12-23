variable "region" {
  default = "eu-west-1"
}

variable "creation_lambda" {
  default = {
    function_name = "msk-autoalarms-creation"
    handler = "creation_lambda.lambda_handler"
    runtime = "python3.12"
    LOG_LEVEL = "INFO"
    timeout          = 900
    memory_size      = 128
    iam_role_name   = "msk-autoalarms-creation-role"
    iam_policy_name = "creation_msk_autoalarm_lambda_policy"
  }
}

variable "delete_lambda" {
  default = {
    function_name = "msk-autoalarms-deletion"
    handler = "delete_lambda.lambda_handler"
    runtime = "python3.12"
    LOG_LEVEL = "INFO"
    timeout          = 900
    memory_size      = 128
  }
}


variable "refresh_lambda" {
  default = {
    function_name = "msk-autoalarms-refresh"
    handler = "refresh_lambda.lambda_handler"
    runtime = "python3.12"
    LOG_LEVEL = "INFO"
    timeout          = 900
    memory_size      = 128
    schedule_expression = "cron(0 12 ? * FRI *)"
    # schedule_expression = "cron(*/10 * * * ? *)"
    iam_policy_name = "refresh_msk_autoalarm_lambda_policy"
  }
}

variable "kms_key_id" {
  description = "KMS key ARN for encryption. Null uses AWS-managed encryption."
  type        = string
  default     = null
}

variable "log_group_retention_days" {
  default = 7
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

variable "teams_webhook_url" {
  description = "Microsoft Teams webhook URL for notifications. Empty disables them."
  type        = string
  default     = ""
  sensitive   = true
}

variable "account_id_mapping" {
  description = "Map of AWS account IDs to friendly names."
  type        = map(string)
  default     = {}
}

variable "alarm_tags" {
  description = "A map of tags to apply to the CloudWatch alarms."
  type        = map(string)
  default     = {}
}

variable "default_tags" {
  description = "Default tags for this module."
  type        = map(string)
  default = {
    Project   = "AutoAlarms MSK"
    ManagedBy = "Terraform"
  }
}

# variable "DD_API_KEY" {
#   description = "Datadog API key for integration."
#   type        = string
#   sensitive = true 
# }

# variable "DD_SITE" {
#   description = "Datadog Site for integration."
#   type        = string
#   sensitive = true 
# }