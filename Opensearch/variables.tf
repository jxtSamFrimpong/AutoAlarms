variable "region" {
  default = "eu-west-1"
}

variable "kms_key_id" {
#   default     = "arn:aws:kms:eu-west-1:482004427340:key/2525cbf6-510e-4e8e-ba7c-97d080f4a772"
#  default =  "arn:aws:kms:eu-west-1:364122415369:key/mrk-33ea2c6dc908483a9aeb2d23ee5fe90c"
}

variable "create_alarms_lambda" {
  default = {
    function_name = "opensearch-create-alarms"
    handler = "main.lambda_handler"
    runtime = "python3.12"
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "364122415369" = "Dev",
        "482004427340" = "Prod"
      }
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
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "364122415369" = "Dev",
        "482004427340" = "Prod"
      }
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
    ALARM_ACTIONS = "arn:aws:sns:eu-west-1:482004427340:hubtel-alerts"
    ACCOUNT_ID_TO_NAME_MAPPING = {
        "364122415369" = "Dev",
        "482004427340" = "Prod"
      }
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
  default = {
    ProductTeam = "Cloud Operations"
    ProductCategory = "Core Infrastructure"
    Name = "Opensearch Auto Alarms"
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