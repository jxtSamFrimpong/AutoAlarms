variable "aws_region" {
  description = "The AWS region to deploy the resources in."
  type        = string
  default     = "eu-west-1"
}

variable "region" {
  default = "eu-west-1"
}

variable "log_group_retention_days" {
  default = 3
}

variable "iam" {
  default = {
    role_name = "cloudwatch_agent_installer_role"
    policy_name = "cloudwatch_agent_installer_policy"
  }
}

variable "creation_lambda" {
  default = {
    function_name = "CloudWatchAgentInstaller"
    account_name = "Prod"
    handler       = "lambda_function.lambda_handler"
    runtime       = "python3.12"
    timeout       = 600
    memory_size   = 256
    LINUX_CW_CONFIG_PARAM_NAME   = "CWAgent-Linux"
    WINDOWS_CW_CONFIG_PARAM_NAME = "CWAgent-Windows"
    
  }
}

variable "ec2_running_state_rule" {
  default = {
    name = "ec2-running-state-rule"
  }
}

variable "ec2_termination_rule" {
  default = {
    name = "ec2-delete-state-rule"
  }
}

variable "delete_lambda" {
  default = {
    function_name = "ec2-delete-state-cleanup-function"
    handler       = "delete_function.lambda_handler"
    runtime       = "python3.12"
    timeout       = 300
    memory_size   = 256
  }
}

variable "refresher_lambda" {
  default = {
    function_name = "ec2-cw-agent-refresh-function"
    handler       = "refresher_lambda_function.lambda_handler"
    runtime       = "python3.12"
    timeout       = 600
    memory_size   = 256
    schedule_expression = "cron(0 12 ? * SUN *)"
    schedule_2min_expression = "cron(*/2 * * * ? *)"
    event_rule_name = "ec2-cw-agent-refresh-rule"
  }
  
}

variable "teams_webhook_url" {
  description = "The Microsoft Teams webhook URL"
  type        = string
  default = ""
}

variable "kms_key_id" {
    #default     = "arn:aws:kms:eu-west-1:111111111111:key/00000000-0000-0000-0000-000000000000"
    default = "arn:aws:kms:eu-west-1:222222222222:key/mrk-00000000000000000000000000000000"
}

variable "alarm_actions" {
  default = "arn:aws:sns:eu-west-1:111111111111:hubtel-alerts"
}

variable "default_tags" {
  description = "Default tags to apply to all resources in this module."
  type        = map(string)
  default     = {
    Environment = "Production"
    Project     = "EC2 Auto CW-Agent Installer"
    ProductCategory = "Core Infrastructure"
    ProductTeam = "Cloud Operations"
    ManagedBy   = "Terraform"
    Name       = "EC2 Auto CW-Agent Installer"
  }
}

variable "DD_API_KEY" {
  description = "Datadog API key for integration."
  type        = string
  sensitive = true 
}

variable "DD_SITE" {
  description = "Datadog Site for integration."
  type        = string
  sensitive = true 
}


variable "lambda_s3_key" {
  default = "Prod-Ireland-CloudWatchAgentInstaller.zip"
}

variable "vpc_id" {
  default = "vpc-00000000000000000"
}

variable "subnets" {
  default = ["subnet-00000000000000001", "subnet-00000000000000002", "subnet-00000000000000003"]
}

variable "force_install" {
  description = "Force reinstall/upgrade Datadog agent even if already installed"
  type        = string
  default     = "false"
}

# --- Monitoring Exclusion Filters ---
# All instances receive the CloudWatch agent.
# Use these filters to exclude specific instances from Datadog or CloudWatch alarm creation.
#
# Tag filter format:
#   {"TagKey": ["value1", "value2"]}   exact value match (case-insensitive)
#   {"TagKey": ["*"]}                  match any instance that has this tag key
#
# See docs/MONITORING_CONFIGURATION.md for examples.

variable "datadog_exclusion_tags" {
  description = "JSON string of tags that exclude instances from Datadog installation. Instances matching any entry are skipped. Use [\"*\"] to match any value for a tag key."
  type        = string
  default     = "{}"

  # Examples:
  #
  # Exclude all EKS nodes:
  # jsonencode({ "eks:cluster-name" = ["*"] })
  #
  # Exclude dev/test/sandbox environments:
  # jsonencode({ "Environment" = ["dev", "test", "sandbox"] })
  #
  # Combined (common setup):
  # jsonencode({
  #   "eks:cluster-name"          = ["*"]
  #   "aws:autoscaling:groupName" = ["*"]
  #   "Environment"               = ["dev", "test", "sandbox"]
  # })
}

variable "alarm_exclusion_tags" {
  description = "JSON string of tags that exclude instances from CloudWatch alarm creation. All instances still receive the CloudWatch agent. Use [\"*\"] to match any value for a tag key."
  type        = string
  default     = "{}"

  # Examples:
  #
  # Skip alarms for all ASG instances (avoid per-instance alarm sprawl):
  # jsonencode({ "aws:autoscaling:groupName" = ["*"] })
  #
  # Skip alarms for dev/test environments:
  # jsonencode({ "Environment" = ["dev", "test"] })
  #
  # Skip alarms for all EKS nodes:
  # jsonencode({ "eks:cluster-name" = ["*"] })
}

variable "dlq_name" {
  default = "LambdaDeadLetterQueue"
}