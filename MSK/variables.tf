variable "region" {
  default = "eu-west-1"
}

variable "creation_lambda" {
  default = {
    function_name = "msk-autoalarms-creation"
    handler = "creation_lambda.lambda_handler"
    runtime = "python3.12"
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:111111111111:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "222222222222" = "Dev",
        "111111111111" = "Prod"
      }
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
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:111111111111:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "222222222222" = "Dev",
        "111111111111" = "Prod"
      }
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
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:111111111111:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "222222222222" = "Dev",
        "111111111111" = "Prod"
      }
    LOG_LEVEL = "INFO"
    timeout          = 900
    memory_size      = 128
    schedule_expression = "cron(0 12 ? * FRI *)"
    # schedule_expression = "cron(*/10 * * * ? *)"
    iam_policy_name = "refresh_msk_autoalarm_lambda_policy"
  }
}

variable "kms_key_id" {
    #default     = "arn:aws:kms:eu-west-1:111111111111:key/00000000-0000-0000-0000-000000000000"
    default = "arn:aws:kms:eu-west-1:222222222222:key/mrk-00000000000000000000000000000000"
}

variable "log_group_retention_days" {
  default = 7
}

variable "alarm_actions" {
  default = [ "arn:aws:sns:eu-west-1:111111111111:hubtel-alerts" ]
}

variable "ok_actions" {
  default = ["arn:aws:sns:eu-west-1:111111111111:hubtel-alerts"]
}

variable "teams_webhook_url" {
  default = ""
}

variable "account_id_mapping" {
  description = "A map of AWS account IDs to friendly names."
  type        = map(string)
  default     = {
    "222222222222" = "Dev",
    "111111111111" = "Prod"
  }
}

variable "alarm_tags" {
  description = "A map of tags to apply to the CloudWatch alarms."
  type        = map(string)
  default     = {}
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