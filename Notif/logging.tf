resource "aws_cloudwatch_log_group" "notifier_lambda" {
  name              = "/aws/lambda/${var.function.name}"
  retention_in_days = var.log_group_retention_days
  kms_key_id        = var.kms_key_id

  tags = {
    Name        = "${var.function.name}-logs"
  }
}