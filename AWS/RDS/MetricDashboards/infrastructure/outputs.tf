output "lambda_function_arn" {
  description = "ARN of the Lambda function"
  value       = aws_lambda_function.dashboard_updater.arn
}

output "lambda_function_name" {
  description = "Name of the Lambda function"
  value       = aws_lambda_function.dashboard_updater.function_name
}

output "lambda_role_arn" {
  description = "ARN of the Lambda execution role"
  value       = aws_iam_role.lambda_execution_role.arn
}

output "dashboard_name" {
  description = "Name of the CloudWatch dashboard managed by this Lambda"
  value       = var.dashboard_name
}

output "dashboard_url" {
  description = "URL to the CloudWatch dashboard"
  value       = "https://${var.region}.console.aws.amazon.com/cloudwatch/home?region=${var.region}#dashboards:name=${var.dashboard_name}"
}

output "lifecycle_rule_arn" {
  description = "ARN of the EventBridge lifecycle rule (RDS instance changes)"
  value       = aws_cloudwatch_event_rule.lifecycle_rule.arn
}

output "scheduled_rule_arn" {
  description = "ARN of the EventBridge scheduled rule (hourly convergence)"
  value       = aws_cloudwatch_event_rule.scheduled_rule.arn
}

output "log_group_name" {
  description = "CloudWatch Logs group for Lambda function"
  value       = aws_cloudwatch_log_group.lambda_log_group.name
}
