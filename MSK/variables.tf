variable "region" {
  default = "eu-west-1"
}

variable "creation_lambda" {
  default = {
    function_name = "msk-autoalarms-creation"
    handler = "creation_lambda.lambda_handler"
    runtime = "python3.12"
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "364122415369" = "Dev",
        "482004427340" = "Prod"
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
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "364122415369" = "Dev",
        "482004427340" = "Prod"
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
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "364122415369" = "Dev",
        "482004427340" = "Prod"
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
    #default     = "arn:aws:kms:eu-west-1:482004427340:key/2525cbf6-510e-4e8e-ba7c-97d080f4a772"
    default = "arn:aws:kms:eu-west-1:364122415369:key/mrk-33ea2c6dc908483a9aeb2d23ee5fe90c"
}

variable "log_group_retention_days" {
  default = 7
}

variable "alarm_actions" {
  default = [ "arn:aws:sns:eu-west-1:482004427340:hubtel-alerts" ]
}

variable "ok_actions" {
  default = ["arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"]
}

variable "teams_webhook_url" {
  default = "https://prod-33.westeurope.logic.azure.com:443/workflows/25e365fc92aa4005a38db3d9843b331c/triggers/manual/paths/invoke?api-version=2016-06-01&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=7B5WBA1zvoAgqeAaFyAExsvo0Wdom9MSxbsVjcpaKog"
}

variable "account_id_mapping" {
  description = "A map of AWS account IDs to friendly names."
  type        = map(string)
  default     = {
    "364122415369" = "Dev",
    "482004427340" = "Prod"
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