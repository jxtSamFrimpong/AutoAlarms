variable "region" {
  default = "eu-west-1"
}

variable "alarm_created_rule" {
  default = {
    name = "alarm-created-rule"
  }
}

variable "alarm_deleted_rule" {
  default = {
    name = "alarm-deleted-rule"
  }
}

variable "function" {
  default = {
    name = "autoalarms-notification"
    handler = "lambda_handler.handler"
    runtime = "python3.12"
    timeout = 60
    memory_size = 128
  }
}

variable "notifications" {
  default = {
    WEBHOOK_URL = ""
    PLATFORM = "Teams"
  }
}

variable "log_group_retention_days" {
  default = 7
}

variable "kms_key_id" {
  description = "KMS key ARN for encryption. Null uses AWS-managed encryption."
  type        = string
  default     = null
}

variable "default_tags" {
  description = "Default tags for this module."
  type        = map(string)
  default = {
    Project   = "AutoAlarms Notifications"
    ManagedBy = "Terraform"
  }
}
