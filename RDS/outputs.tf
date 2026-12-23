# ============================================================================
# Outputs for RDS Auto-Alarms Module
# ============================================================================

output "creation_lambda_arn" {
  description = "ARN of the creation Lambda function"
  value       = module.hubtel_lambda_module_creation.lambda_function_arn
}

output "creation_lambda_name" {
  description = "Name of the creation Lambda function"
  value       = module.hubtel_lambda_module_creation.lambda_function_name
}

output "delete_lambda_arn" {
  description = "ARN of the deletion Lambda function"
  value       = module.hubtel_lambda_module_deletion.lambda_function_arn
}

output "delete_lambda_name" {
  description = "Name of the deletion Lambda function"
  value       = module.hubtel_lambda_module_deletion.lambda_function_name
}

output "refresh_lambda_arn" {
  description = "ARN of the refresh Lambda function"
  value       = module.hubtel_lambda_module_refresh.lambda_function_arn
}

output "refresh_lambda_name" {
  description = "Name of the refresh Lambda function"
  value       = module.hubtel_lambda_module_refresh.lambda_function_name
}

output "iam_role_arn" {
  description = "ARN of the IAM role used by Lambda functions"
  value       = module.hubtel_lambda_module_creation.role_arn
}

output "iam_role_name" {
  description = "Name of the IAM role used by Lambda functions"
  value       = element(split("/", module.hubtel_lambda_module_creation.role_arn), length(split("/", module.hubtel_lambda_module_creation.role_arn)) - 1)
}

output "eventbridge_rules" {
  description = "EventBridge rule names"
  value = {
    instance_create = aws_cloudwatch_event_rule.rds_instance_create_rule.name
    cluster_create  = aws_cloudwatch_event_rule.rds_cluster_create_rule.name
    instance_delete = aws_cloudwatch_event_rule.rds_instance_delete_rule.name
    cluster_delete  = aws_cloudwatch_event_rule.rds_cluster_delete_rule.name
    refresh         = aws_cloudwatch_event_rule.rds_refresh_schedule.name
  }
}
