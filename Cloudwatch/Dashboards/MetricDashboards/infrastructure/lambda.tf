data "archive_file" "lambda_package" {
  type        = "zip"
  source_dir  = "${path.module}/src"
  output_path = "${path.module}/lambda_package.zip"
}

resource "aws_lambda_function" "dashboard_updater" {
  function_name    = "opensearch-dashboard-updater"
  description      = "Event-driven dashboard updater for OpenSearch domains (Full Refresh pattern)"
  role             = aws_iam_role.lambda_execution_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  timeout          = var.lambda_timeout
  memory_size      = var.lambda_memory
  filename         = data.archive_file.lambda_package.output_path
  source_code_hash = data.archive_file.lambda_package.output_base64sha256

  tracing_config {
    mode = "Active"
  }

  environment {
    variables = {
      DASHBOARD_NAME = var.dashboard_name
      ACCOUNT_ID     = local.account_id
      LOG_LEVEL      = var.log_level
    }
  }

  depends_on = [aws_cloudwatch_log_group.lambda_log_group]
}

resource "aws_cloudwatch_log_group" "lambda_log_group" {
  name              = "/aws/lambda/${var.dashboard_name}"
  retention_in_days = var.log_retention_days
}
