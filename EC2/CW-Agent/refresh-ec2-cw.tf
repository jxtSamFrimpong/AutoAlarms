# # This resource defines the Lambda function itself.
# resource "aws_lambda_function" "alarms_refresher" {
#   filename = data.archive_file.cloudwatch_agent_installer_lambda.output_path
#   source_code_hash = data.archive_file.cloudwatch_agent_installer_lambda.output_base64sha256
#   function_name    = var.refresher_lambda.function_name
#   role             = aws_iam_role.cloudwatch_agent_installer_role.arn
#   handler          = var.refresher_lambda.handler
#   runtime          = var.refresher_lambda.runtime
#   timeout          = var.refresher_lambda.timeout
#   memory_size = var.refresher_lambda.memory_size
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
#         ALARM_CREATION_LAMBDA_NAME = var.creation_lambda.function_name
#         ALARM_CREATION_LAMBDA_NAME = var.creation_lambda.function_name
#     }
#   }

# }

# # --- EventBridge Rule and Target ---
# # This EventBridge rule listens for EC2 state changes.
# # It specifically triggers on a schedule.
# resource "aws_cloudwatch_event_rule" "weekly_refresher_rule" {
#   name                = var.refresher_lambda.event_rule_name
#   description         = "Triggers the alarm refresher Lambda every Sunday at 3 AM."
#   schedule_expression = var.refresher_lambda.schedule_expression
# }

# # This resource links the EventBridge rule to the new Lambda function.
# resource "aws_cloudwatch_event_target" "refresher_lambda_target" {
#   rule      = aws_cloudwatch_event_rule.weekly_refresher_rule.name
#   arn       = aws_lambda_function.alarms_refresher.arn
# }

# # --- Lambda Permission ---
# # This permission allows the EventBridge service to invoke the Lambda function.
# resource "aws_lambda_permission" "allow_refresher_eventbridge" {
#   statement_id  = "AllowExecutionFromEventBridge"
#   action        = "lambda:InvokeFunction"
#   function_name = aws_lambda_function.alarms_refresher.function_name
#   principal     = "events.amazonaws.com"
#   source_arn    = aws_cloudwatch_event_rule.weekly_refresher_rule.arn
# }