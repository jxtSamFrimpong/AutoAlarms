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
    #default     = "arn:aws:kms:eu-west-1:111111111111:key/00000000-0000-0000-0000-000000000000"
    default = "arn:aws:kms:eu-west-1:222222222222:key/mrk-00000000000000000000000000000000"
}

variable "default_tags" {
  description = "Default tags to apply to all resources in this module."
  type        = map(string)
  default     = {
    Environment = "Production"
    Project     = "MSK Auto Alarms"
    ProductCategory = "Core Infrastructure"
    ProductTeam = "Cloud Operations"
    ManagedBy   = "Terraform"
    Name       = "MSK Auto Alarms"
  }
}