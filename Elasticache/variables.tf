variable "account_name" {
  description = "Friendly account name used to prefix alarm names. Empty means no prefix."
  type        = string
  default     = ""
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
  description = "KMS key ARN for encryption. Null uses AWS-managed encryption."
  type        = string
  default     = null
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
  description = "Default tags for this module."
  type        = map(string)
  default = {
    Project   = "AutoAlarms ElastiCache"
    ManagedBy = "Terraform"
  }
}
