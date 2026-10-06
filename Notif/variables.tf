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
    #default     = "arn:aws:kms:eu-west-1:482004427340:key/2525cbf6-510e-4e8e-ba7c-97d080f4a772"
    default = "arn:aws:kms:eu-west-1:364122415369:key/mrk-33ea2c6dc908483a9aeb2d23ee5fe90c"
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