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

output "dashboard_url" {
  description = "URL to the CloudWatch dashboard"
  value       = "https://${var.region}.console.aws.amazon.com/cloudwatch/home?region=${var.region}#dashboards:name=${var.dashboard_name}"
}

output "lifecycle_rule_arn" {
  description = "ARN of the EventBridge lifecycle rule"
  value       = aws_cloudwatch_event_rule.lifecycle_rule.arn
}

output "scheduled_rule_arn" {
  description = "ARN of the EventBridge scheduled rule"
  value       = aws_cloudwatch_event_rule.scheduled_rule.arn
}

output "error_alarm_arn" {
  description = "ARN of the Lambda error alarm"
  value       = aws_cloudwatch_metric_alarm.lambda_errors.arn
}

output "throttle_alarm_arn" {
  description = "ARN of the Lambda throttle alarm"
  value       = aws_cloudwatch_metric_alarm.lambda_throttles.arn
}


output "duration_alarm_arn" {
  description = "ARN of the Lambda duration alarm"
  value       = aws_cloudwatch_metric_alarm.lambda_duration.arn
}
