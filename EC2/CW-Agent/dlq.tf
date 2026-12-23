# resource "aws_sns_topic" "dead_letter_queue_topic" {
#   name = var.sns_topic_name
#   kms_master_key_id = var.kms_key_id
# }

# resource "aws_iam_role" "scraper_lambda_exec_role" {
#   name = "${var.scraper_lambda.function_name}-role"
#   assume_role_policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [{
#       Action = "sts:AssumeRole"
#       Effect = "Allow"
#       Principal = {
#         Service = "lambda.amazonaws.com"
#       }
#     }]
#   })
# }

# resource "aws_iam_role_policy" "scraper_lambda_policy" {
#   name = "${var.scraper_lambda.function_name}-policy"
#   role = aws_iam_role.scraper_lambda_exec_role.id
#   policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [
#       {
#         Effect = "Allow",
#         Action = [
#           "logs:CreateLogGroup",
#           "logs:CreateLogStream",
#           "logs:PutLogEvents"
#         ],
#         Resource = "arn:aws:logs:*:*:*"
#       },
#       {
#         Effect = "Allow",
#         Action = [
#           "lambda:InvokeFunction"
#         ],
#         Resource = "*"
#       },
#       {
#         Effect = "Allow",
#         Action = [
#           "sns:Publish"
#         ],
#         Resource = aws_sns_topic.dead_letter_queue_topic.arn
#       }
#     ]
#   })
# }

# resource "aws_cloudwatch_log_group" "scraper_lambda_log_group" {
#   name              = "/aws/lambda/${var.scraper_lambda.function_name}"
#   retention_in_days = var.log_group_retention_days
#   kms_key_id        = var.kms_key_id

#   tags = {
#     Name        = "${var.scraper_lambda.function_name}-logs"
#   }
# }

#     # This data block retrieves the Lambda function code from a zip file.
# data "archive_file" "scraper_lambda_zip" {
#   type        = "zip"
#   source_dir =  "${path.module}/Lambda"
#   output_path = "${path.module}/DLQ.zip"
# }

# # This resource defines the Dead Letter Scraper Lambda function.
# resource "aws_lambda_function" "dead_letter_scraper" {
#   filename         = data.archive_file.scraper_lambda_zip.output_path
#   source_code_hash = data.archive_file.scraper_lambda_zip.output_base64sha256
#   function_name    = var.scraper_lambda.function_name
#   role             = aws_iam_role.scraper_lambda_exec_role.arn
#   handler          = var.scraper_lambda.handler
#   runtime          = var.scraper_lambda.runtime
#   timeout          = var.scraper_lambda.timeout
#   memory_size      = var.scraper_lambda.memory_size
#   kms_key_arn      = var.kms_key_id

#   tracing_config {
#     mode = "Active"
#   }

#   logging_config {
#     log_format = "JSON"
#     log_group  = aws_cloudwatch_log_group.scraper_lambda_log_group.name
#   }
# }

# # --- SNS Subscription ---
# # This subscription links the SNS topic to the new Lambda function.
# resource "aws_sns_topic_subscription" "dead_letter_queue_subscription" {
#   topic_arn = aws_sns_topic.dead_letter_queue_topic.arn
#   protocol  = "lambda"
#   endpoint  = aws_lambda_function.dead_letter_scraper.arn
# }

# # --- Lambda Permissions ---
# # This permission allows the SNS topic to invoke the scraper Lambda function.
# resource "aws_lambda_permission" "allow_sns_invocation" {
#   statement_id  = "AllowExecutionFromSNS"
#   action        = "lambda:InvokeFunction"
#   function_name = aws_lambda_function.dead_letter_scraper.function_name
#   principal     = "sns.amazonaws.com"
#   source_arn    = aws_sns_topic.dead_letter_queue_topic.arn
# }

# variable "sns_topic_name" {
#   description = "The name for the SNS topic."
#   type        = string
#   default     = "CW-Installer-DeadLetterQueueTopic"
# }

# variable "scraper_lambda" {
#   description = "The name for the dead letter scraper Lambda function."
#   default     = {
#     function_name = "DeadLetterScraperFunction"
#     handler       = "scraper_lambda_function.lambda_handler"
#     runtime       = "python3.12"
#     timeout       = 60
#     memory_size   = 256
#   }
# }

# # --- outputs.tf ---
# # This file provides useful outputs after the Terraform deployment.
# output "sns_topic_arn" {
#   description = "The ARN of the created SNS topic."
#   value       = aws_sns_topic.dead_letter_queue_topic.arn
# }

# output "scraper_lambda_arn" {
#   description = "The ARN of the created dead letter scraper Lambda function."
#   value       = aws_lambda_function.dead_letter_scraper.arn
# }