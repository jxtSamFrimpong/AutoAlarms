data "archive_file" "creation_lambda" {
  type =  "zip"
  source_dir = "${path.module}/Lambda"
  output_path = "${path.module}/Lambda/creation_lambda.zip"
}

data "archive_file" "delete_lambda" {
  type =  "zip"
  source_dir = "${path.module}/Lambda"
  output_path = "${path.module}/Lambda/delete_lambda.zip"
}

data "archive_file" "refresh_lambda" {
  type =  "zip"
  source_dir = "${path.module}/Lambda"
  output_path = "${path.module}/Lambda/refresh_lambda.zip"
}

# --- Lambda Functions ---
# Creation Lambda: Triggered by MSK cluster creation events.
resource "aws_lambda_function" "creation_lambda" {
    filename = data.archive_file.creation_lambda.output_path
    source_code_hash = data.archive_file.creation_lambda.output_base64sha256
  function_name    = var.creation_lambda.function_name
  handler          = var.creation_lambda.handler
  runtime          = var.creation_lambda.runtime
  role             = aws_iam_role.msk_alarm_lambda_role.arn
  timeout          = var.creation_lambda.timeout
  memory_size = var.creation_lambda.memory_size
  kms_key_arn = var.kms_key_id

  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group = aws_cloudwatch_log_group.creation_lambda.name
  }

  environment {
    variables = {
      ALARM_ACTIONS       = join(",", var.alarm_actions)
      OK_ACTIONS          = join(",", var.ok_actions)
      ALARM_TAGS          = jsonencode(merge(var.alarm_tags, var.default_tags))
      ACCOUNT_ID_MAPPING  = jsonencode(var.account_id_mapping)
      CPU_CONFIG          = jsonencode(var.CPUUtilization)
      DISK_CONFIG         = jsonencode(var.KafkaDataLogsDiskUsed)
      MEMORY_CONFIG       = jsonencode(var.HeapMemoryAfterGC)
    }
  }
}

# Deletion Lambda: Triggered by MSK cluster deletion events.
resource "aws_lambda_function" "delete_lambda" {
    filename =  data.archive_file.delete_lambda.output_path
    source_code_hash = data.archive_file.delete_lambda.output_base64sha256
  function_name    = var.delete_lambda.function_name
  handler          = var.delete_lambda.handler
  runtime          = var.delete_lambda.runtime
  role             = aws_iam_role.msk_alarm_lambda_role.arn
  timeout          = var.delete_lambda.timeout
  memory_size = var.delete_lambda.memory_size
  kms_key_arn = var.kms_key_id

  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group = aws_cloudwatch_log_group.delete_lambda.name
  }

  environment {
    variables = {
      TEAMS_WEBHOOK_URL = var.teams_webhook_url
    }
  }
}

# Refresh Lambda: Triggered on a schedule to update all alarms.
resource "aws_lambda_function" "refresh_lambda" {
    filename = data.archive_file.refresh_lambda.output_path
    source_code_hash = data.archive_file.refresh_lambda.output_base64sha256
  function_name    = var.refresh_lambda.function_name
  handler          = var.refresh_lambda.handler
  runtime          = var.refresh_lambda.runtime
  role             = aws_iam_role.msk_alarm_lambda_role.arn
  timeout          = var.refresh_lambda.timeout
  memory_size = var.refresh_lambda.memory_size
  kms_key_arn = var.kms_key_id

  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group = aws_cloudwatch_log_group.refresh_lambda.name
  }

  environment {
    variables = {
      CREATION_LAMBDA_NAME = aws_lambda_function.creation_lambda.function_name
    }
  }
}