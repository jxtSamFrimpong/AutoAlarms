# outputs.tf
# Exposes important information about the created resources.
output "creation_lambda_arn" {
  description = "The ARN of the Lambda function that creates alarms."
  value       = aws_lambda_function.creation_lambda.arn
}

output "delete_lambda_arn" {
  description = "The ARN of the Lambda function that deletes alarms."
  value       = aws_lambda_function.delete_lambda.arn
}

output "refresh_lambda_arn" {
  description = "The ARN of the Lambda function that refreshes alarms."
  value       = aws_lambda_function.refresh_lambda.arn
}