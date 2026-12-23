output "config_bucket" {
  description = "Bucket that holds the configuration."
  value       = aws_s3_bucket.config.id
}

output "function_name" {
  description = "Name of the Lambda function."
  value       = aws_lambda_function.function.function_name
}

output "log_group" {
  description = "Where the function logs what it did."
  value       = aws_cloudwatch_log_group.function.name
}

output "queue_url" {
  description = "Queue that carries events and work."
  value       = aws_sqs_queue.queue.url
}

output "dead_letter_queue_url" {
  description = "Queue with work that failed repeatedly."
  value       = aws_sqs_queue.dead_letters.url
}
