# ============================================================================
# RDS Auto-Alarms - Main Terraform Configuration
# ============================================================================

# Read module version from Spacelift config
locals {
  spacelift_config = yamldecode(file("${path.module}/.spacelift/config.yml"))
  module_version   = local.spacelift_config.module_version

  # Comprehensive tags for all resources in this module
  resource_tags = merge(
    var.default_tags,
    {
      AutoAlarmsVersion = local.module_version
      AutoAlarmsModule  = "RDS"
    }
  )
}

# Data sources for Lambda deployment packages (commented out - using hubtel_lambda_module)
# data "archive_file" "creation_lambda" {
#   type        = "zip"
#   source_dir  = "${path.module}/Lambda"
#   output_path = "${path.module}/Lambda/creation_lambda.zip"
#   excludes    = ["*.zip", "**/__pycache__", "**/*.pyc", "**/tests"]
# }

# data "archive_file" "delete_lambda" {
#   type        = "zip"
#   source_dir  = "${path.module}/Lambda"
#   output_path = "${path.module}/Lambda/delete_lambda.zip"
#   excludes    = ["*.zip", "**/__pycache__", "**/*.pyc", "**/tests"]
# }

# data "archive_file" "refresh_lambda" {
#   type        = "zip"
#   source_dir  = "${path.module}/Lambda"
#   output_path = "${path.module}/Lambda/refresh_lambda.zip"
#   excludes    = ["*.zip", "**/__pycache__", "**/*.pyc", "**/tests"]
# }

# ============================================================================
# Creation Lambda Function - Using Hubtel Lambda Module
# ============================================================================

# resource "aws_lambda_function" "creation_lambda" {
#   filename         = data.archive_file.creation_lambda.output_path
#   source_code_hash = data.archive_file.creation_lambda.output_base64sha256
#   function_name    = var.creation_lambda.function_name
#   handler          = "create_alarms_lambda.${var.creation_lambda.handler}"
#   runtime          = var.creation_lambda.runtime
#   role             = aws_iam_role.rds_alarm_lambda_role.arn
#   timeout          = var.creation_lambda.timeout
#   memory_size      = var.creation_lambda.memory_size
#   kms_key_arn      = var.kms_key_id

#   tracing_config {
#     mode = "Active"
#   }

#   logging_config {
#     log_format = "JSON"
#     log_group  = aws_cloudwatch_log_group.creation_lambda.name
#   }

#   environment {
#     variables = {
#       ACCOUNT_NAME        = var.account_name
#       ACCOUNT_ID_MAPPING  = jsonencode(var.account_id_mapping)
#       ALARM_ACTIONS       = join(",", var.alarm_actions)
#       OK_ACTIONS          = join(",", var.ok_actions)
#       CUSTOM_METRICS      = jsonencode(var.custom_metrics)
#       LOG_LEVEL           = "INFO"
#     }
#   }

#   tags = var.default_tags
# }

module "hubtel_lambda_module_creation" {
  source  = "spacelift.io/hubtel/hubtel_lambda_module/default"
  version = "1.1.0"

  # Required inputs
  account_name          = var.account_name
  code_source_directory = "${path.module}/Lambda"
  function_name         = var.creation_lambda.function_name
  handler               = "create_alarms_lambda.${var.creation_lambda.handler}"
  memory_size           = var.creation_lambda.memory_size
  lambda_timeout        = var.creation_lambda.timeout

  environment_variables = {
    ACCOUNT_NAME                       = var.account_name
    ACCOUNT_ID_MAPPING                 = jsonencode(var.account_id_mapping)
    ALARM_ACTIONS                      = join(",", var.alarm_actions)
    OK_ACTIONS                         = join(",", var.ok_actions)
    CUSTOM_METRICS                     = jsonencode(var.custom_metrics)
    LOG_LEVEL                          = "INFO"
    MODULE_VERSION                     = local.module_version
    ENABLE_FREE_STORAGE_LOW_ALARM      = tostring(var.enable_free_storage_low_alarm)
    ENABLE_FREE_STORAGE_VERY_LOW_ALARM = tostring(var.enable_free_storage_very_low_alarm)
  }

  lambda_s3_key      = var.lambda_s3_key
  private_subnet_ids = var.subnets
  region             = var.region
  vpc_id             = var.vpc_id

}

# ============================================================================
# Deletion Lambda Function - Using Hubtel Lambda Module
# ============================================================================

# resource "aws_lambda_function" "delete_lambda" {
#   filename         = data.archive_file.delete_lambda.output_path
#   source_code_hash = data.archive_file.delete_lambda.output_base64sha256
#   function_name    = var.delete_lambda.function_name
#   handler          = "delete_alarms_lambda.${var.delete_lambda.handler}"
#   runtime          = var.delete_lambda.runtime
#   role             = aws_iam_role.rds_alarm_lambda_role.arn
#   timeout          = var.delete_lambda.timeout
#   memory_size      = var.delete_lambda.memory_size
#   kms_key_arn      = var.kms_key_id

#   tracing_config {
#     mode = "Active"
#   }

#   logging_config {
#     log_format = "JSON"
#     log_group  = aws_cloudwatch_log_group.delete_lambda.name
#   }

#   environment {
#     variables = {
#       ACCOUNT_NAME       = var.account_name
#       ACCOUNT_ID_MAPPING = jsonencode(var.account_id_mapping)
#       LOG_LEVEL          = "INFO"
#     }
#   }

#   tags = var.default_tags
# }

module "hubtel_lambda_module_deletion" {
  source  = "spacelift.io/hubtel/hubtel_lambda_module/default"
  version = "1.1.0"

  # Required inputs
  account_name          = var.account_name
  code_source_directory = "${path.module}/Lambda"
  function_name         = var.delete_lambda.function_name
  handler               = "delete_alarms_lambda.${var.delete_lambda.handler}"
  memory_size           = var.delete_lambda.memory_size
  lambda_timeout        = var.delete_lambda.timeout

  environment_variables = {
    ACCOUNT_NAME       = var.account_name
    ACCOUNT_ID_MAPPING = jsonencode(var.account_id_mapping)
    LOG_LEVEL          = "INFO"
    MODULE_VERSION     = local.module_version
  }

  lambda_s3_key      = var.lambda_s3_key
  private_subnet_ids = var.subnets
  region             = var.region
  vpc_id             = var.vpc_id

}

# ============================================================================
# Refresh Lambda Function - Using Hubtel Lambda Module
# ============================================================================

# resource "aws_lambda_function" "refresh_lambda" {
#   filename         = data.archive_file.refresh_lambda.output_path
#   source_code_hash = data.archive_file.refresh_lambda.output_base64sha256
#   function_name    = var.refresh_lambda.function_name
#   handler          = "refresh_alarms_lambda.${var.refresh_lambda.handler}"
#   runtime          = var.refresh_lambda.runtime
#   role             = aws_iam_role.rds_alarm_lambda_role.arn
#   timeout          = var.refresh_lambda.timeout
#   memory_size      = var.refresh_lambda.memory_size
#   kms_key_arn      = var.kms_key_id

#   tracing_config {
#     mode = "Active"
#   }

#   logging_config {
#     log_format = "JSON"
#     log_group  = aws_cloudwatch_log_group.refresh_lambda.name
#   }

#   environment {
#     variables = {
#       CREATION_LAMBDA_NAME = aws_lambda_function.creation_lambda.function_name
#       LOG_LEVEL            = "INFO"
#     }
#   }

#   tags = var.default_tags
# }

module "hubtel_lambda_module_refresh" {
  source  = "spacelift.io/hubtel/hubtel_lambda_module/default"
  version = "1.1.0"

  # Required inputs
  account_name          = var.account_name
  code_source_directory = "${path.module}/Lambda"
  function_name         = var.refresh_lambda.function_name
  handler               = "refresh_alarms_lambda.${var.refresh_lambda.handler}"
  memory_size           = var.refresh_lambda.memory_size
  lambda_timeout        = var.refresh_lambda.timeout

  environment_variables = {
    CREATION_LAMBDA_NAME = module.hubtel_lambda_module_creation.lambda_function_name
    LOG_LEVEL            = "INFO"
    MODULE_VERSION       = local.module_version
  }

  lambda_s3_key      = var.lambda_s3_key
  private_subnet_ids = var.subnets
  region             = var.region
  vpc_id             = var.vpc_id

}
