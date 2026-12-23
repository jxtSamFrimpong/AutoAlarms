# ============================================================================
# RDS Auto-Alarms - Main Terraform Configuration
# ============================================================================

locals {
  module_version = "0.3.0"

  # Comprehensive tags for all resources in this module
  resource_tags = merge(
    var.default_tags,
    {
      AutoAlarmsVersion = local.module_version
      AutoAlarmsModule  = "RDS"
    }
  )
}

# ============================================================================
# Creation Lambda Function
# ============================================================================

module "creation" {
  source = "../modules/lambda"

  source_dir    = "${path.module}/Lambda"
  function_name = var.creation_lambda.function_name
  handler       = "create_alarms_lambda.${var.creation_lambda.handler}"
  runtime       = var.creation_lambda.runtime
  memory_size   = var.creation_lambda.memory_size
  timeout       = var.creation_lambda.timeout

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

  subnet_ids         = var.subnet_ids
  security_group_ids = var.security_group_ids
  kms_key_arn        = var.kms_key_id
  log_retention_days = var.log_group_retention_days
  tags               = local.resource_tags
}

# ============================================================================
# Deletion Lambda Function
# ============================================================================

module "deletion" {
  source = "../modules/lambda"

  source_dir    = "${path.module}/Lambda"
  function_name = var.delete_lambda.function_name
  handler       = "delete_alarms_lambda.${var.delete_lambda.handler}"
  runtime       = var.delete_lambda.runtime
  memory_size   = var.delete_lambda.memory_size
  timeout       = var.delete_lambda.timeout

  environment_variables = {
    ACCOUNT_NAME       = var.account_name
    ACCOUNT_ID_MAPPING = jsonencode(var.account_id_mapping)
    LOG_LEVEL          = "INFO"
    MODULE_VERSION     = local.module_version
  }

  subnet_ids         = var.subnet_ids
  security_group_ids = var.security_group_ids
  kms_key_arn        = var.kms_key_id
  log_retention_days = var.log_group_retention_days
  tags               = local.resource_tags
}

# ============================================================================
# Refresh Lambda Function
# ============================================================================

module "refresh" {
  source = "../modules/lambda"

  source_dir    = "${path.module}/Lambda"
  function_name = var.refresh_lambda.function_name
  handler       = "refresh_alarms_lambda.${var.refresh_lambda.handler}"
  runtime       = var.refresh_lambda.runtime
  memory_size   = var.refresh_lambda.memory_size
  timeout       = var.refresh_lambda.timeout

  environment_variables = {
    CREATION_LAMBDA_NAME = module.creation.lambda_function_name
    LOG_LEVEL            = "INFO"
    MODULE_VERSION       = local.module_version
  }

  subnet_ids         = var.subnet_ids
  security_group_ids = var.security_group_ids
  kms_key_arn        = var.kms_key_id
  log_retention_days = var.log_group_retention_days
  tags               = local.resource_tags
}
