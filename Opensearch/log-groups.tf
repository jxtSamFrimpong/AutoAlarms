resource "aws_cloudwatch_log_group" "create_alarms_lambda" {
  name              = "/aws/lambda/${var.create_alarms_lambda.function_name}"
  retention_in_days = var.log_group_retention_days
  kms_key_id        = var.kms_key_id

  tags = {
    Name        = "${var.create_alarms_lambda.function_name}-logs"
    # Environment = "Production" # Or your desired environment tag
  }
}

resource "aws_cloudwatch_log_group" "delete_alarms_lambda" {
  name              = "/aws/lambda/${var.delete_alarms_lambda.function_name}"
  retention_in_days = var.log_group_retention_days
  kms_key_id        = var.kms_key_id

  tags = {
    Name        = "${var.delete_alarms_lambda.function_name}-logs"
    # Environment = "Production" # Or your desired environment tag
  }
}

resource "aws_cloudwatch_log_group" "refresh_alarms_lambda" {
  name              = "/aws/lambda/${var.refresh_alarms_lambda.function_name}"
  retention_in_days = var.log_group_retention_days
  kms_key_id        = var.kms_key_id

  tags = {
    Name        = "${var.refresh_alarms_lambda.function_name}-logs"
    # Environment = "Production" # Or your desired environment tag
  }
}