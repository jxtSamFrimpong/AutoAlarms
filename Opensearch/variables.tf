variable "region" {
  default = "eu-west-1"
}

variable "kms_key_id" {
  description = "KMS key ARN for encryption. Null uses AWS-managed encryption."
  type        = string
  default     = null
}

variable "alarm_actions" {
  description = "ARNs to notify when an alarm enters the ALARM or OK state (e.g. SNS topics)."
  type        = list(string)
  default     = []
}

variable "account_id_mapping" {
  description = "Map of AWS account IDs to friendly names."
  type        = map(string)
  default     = {}
}

variable "teams_webhook_url" {
  description = "Microsoft Teams webhook URL for notifications. Empty disables them."
  type        = string
  default     = ""
  sensitive   = true
}

variable "create_alarms_lambda" {
  default = {
    function_name = "opensearch-create-alarms"
    handler = "main.lambda_handler"
    runtime = "python3.12"
    LOG_LEVEL = "INFO"
    timeout          = 300 # 5 minutes
    memory_size      = 128
  }
}

variable "delete_alarms_lambda" {
  default = {
    function_name = "opensearch-delete-alarms"
    handler = "main.lambda_handler"
    runtime = "python3.12"
    LOG_LEVEL = "INFO"
    timeout          = 300 # 5 minutes
    memory_size      = 128
  }
}

variable "refresh_alarms_lambda" {
  default = {
    function_name = "opensearch-refresh-alarms"
    handler = "main.lambda_handler"
    runtime = "python3.12"
    LOG_LEVEL = "DEBUG"
    timeout          = 300 # 5 minutes
    memory_size      = 128
  }
}

variable "NOTIFICATION" {
  default = {
    WEBHOOK_URL = ""
    PLATFORM    = "msteams"
  }
}

variable "log_group_retention_days" {
  default = 14
}

variable "default_tags" {
  description = "Default tags for this module."
  type        = map(string)
  default = {
    Project   = "AutoAlarms OpenSearch"
    ManagedBy = "Terraform"
  }
}

variable "eventbridge_creation_rule" {
  default = {
    name = "opensearch-domain-creation-alarm-trigger"
  }
  
}

variable "eventbridge_deletion_rule" {
  default = {
    name = "opensearch-domain-deletion-alarm-trigger"
  }
  
}

variable "eventbridge_refresh_rule" {
  default = {
    name = "opensearch-weekly-alarm-refresh"
    cron = "cron(30 3 ? * SUN *)"
  }
  
}