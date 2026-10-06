
data "archive_file" "notifier_lambda" {
  type =  "zip"
  source_dir = "${path.module}/Lambda"
  output_path = "${path.module}/Lambda/notifier_lambda.zip"
}

# The Lambda function resource
resource "aws_lambda_function" "notifier_lambda" {
  filename         = data.archive_file.notifier_lambda.output_path
  source_code_hash = data.archive_file.notifier_lambda.output_base64sha256
  function_name    = local.lambda_function_name
  role             = aws_iam_role.lambda_execution_role.arn
  handler          = var.function.handler
  runtime          = var.function.runtime
  timeout          = var.function.timeout
  memory_size      = var.function.memory_size
  kms_key_arn      = var.kms_key_id
  
  
  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group = aws_cloudwatch_log_group.notifier_lambda.name
  }


  environment {
    variables = {
      TEAMS_WEBHOOK_URL = local.teams_webhook_url
      NOTIFICATION_PLATFORM = local.notification_platform
    }
  }
}