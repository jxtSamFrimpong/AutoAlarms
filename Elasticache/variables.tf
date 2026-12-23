variable "account_name" {
  description = "The name of the AWS account to use as a prefix for alarms."
  type        = string
  default     = "Dev"
}

variable "alarm_actions" {
  description = "List of ARN(s) for the actions to take when an alarm is in ALARM state (e.g., SNS topic)."
  type        = list(string)
  default     = ["arn:aws:sns:eu-west-1:111111111111:hubtel-alerts"]
}

variable "ok_actions" {
  description = "List of ARN(s) for the actions to take when an alarm is in OK state."
  type        = list(string)
  default     = ["arn:aws:sns:eu-west-1:111111111111:hubtel-alerts"]
}

variable "teams_webhook_url" {
  description = "MS Teams webhook URL for deletion notifications."
  type        = string
  default     = ""
}

variable "alarm_configs" {
  description = "A map of alarm configurations, mirroring the variables.tf file provided."
  type = map(object({
    datapoints_to_alarm = number
    evaluation_periods  = number
    period              = number
    statistic           = optional(string, "Average")
    threshold           = number
    treat_missing_data  = string
  }))
  default = {
    Evictions = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 60
      statistic           = "Sum"
      threshold           = 1
      treat_missing_data  = "missing"
    }
    DatabaseMemoryUsagePercentage = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 300
      statistic           = "Average"
      threshold           = 70
      treat_missing_data  = "missing"
    }
    "EngineCPUUtilization >= 60" = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 300
      statistic           = "Average"
      threshold           = 60
      treat_missing_data  = "missing"
    }
    "EngineCPUUtilization >= 90" = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 300
      statistic           = "Average"
      threshold           = 90
      treat_missing_data  = "missing"
    }
    CurrConnections = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 300
      statistic           = "Average"
      threshold           = 1000
      treat_missing_data  = "missing"
    }
    NewConnections = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 300
      statistic           = "Average"
      threshold           = 50
      treat_missing_data  = "missing"
    }
    FreeableSwapMems = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 300
      statistic           = "Average"
      threshold           = 1
      treat_missing_data  = "missing"
    }
    ReplicationLag = {
      datapoints_to_alarm = 1
      evaluation_periods  = 1
      period              = 300
      statistic           = "Average"
      threshold           = 50
      treat_missing_data  = "missing"
    }
  }
}

variable "kms_key_id" {
  #default     = "arn:aws:kms:eu-west-1:111111111111:key/00000000-0000-0000-0000-000000000000"
  default = "arn:aws:kms:eu-west-1:222222222222:key/mrk-00000000000000000000000000000000"
}

variable "region" {
  default = "eu-west-1"
}



variable "schedule" {
  default = "cron(0 0 ? * MON *)"

}

variable "elasticache_alarm_manager" {
  default = {
    function_name = "elasticache-alarm-manager"
    handler       = "alarm_manager.lambda_handler"
    runtime       = "python3.12"
    timeout       = 900
    memory_size   = 256
    iam_role_name = "elasticache-alarm-manager-lambda-role"
    iam_policy_name = "elasticache-alarm-manager-lambda-policy"
  }
}

variable "log_group_retention_days" {
  default = 3
}

variable "creation_event" {
  default = {
    name = "elasticache-creation-event"
  }
  
}

variable "deletion_event" {
  default = {
    name = "elasticache-deletion-event"
  }
}

variable "refresh_event" {
  default = {
    name = "elasticache-refresh-schedule"
    schedule_expression = "cron(0 0 ? * MON *)"
  }
  
}

variable "default_tags" {
  description = "Default tags to apply to all resources in this module."
  type        = map(string)
  default = {
    Environment     = "Production"
    Project         = "Auto Alarms Elasticache"
    ProductCategory = "Core Infrastructure"
    ProductTeam     = "Cloud Operations"
    ManagedBy       = "Terraform"
    Name            = "Auto Alarms Elasticache"
  }
}