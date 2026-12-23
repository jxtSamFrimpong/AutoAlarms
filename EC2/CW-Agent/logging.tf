# resource "aws_cloudwatch_log_group" "cloudwatch_agent_installer_log_group" {
#   name              = "/aws/lambda/${var.creation_lambda.function_name}"
#   retention_in_days = var.log_group_retention_days
#   kms_key_id        = var.kms_key_id

#   tags = {
#     Name        = "${var.creation_lambda.function_name}-logs"
#   }
# }

resource "aws_cloudwatch_log_group" "delete_lambda" {
  name              = "/aws/lambda/${var.delete_lambda.function_name}"
  retention_in_days = var.log_group_retention_days
  kms_key_id        = var.kms_key_id

  tags = {
    Name        = "${var.delete_lambda.function_name}-logs"
  }
}

# resource "aws_cloudwatch_log_group" "refresh_lambda" {
#   name              = "/aws/lambda/${var.refresher_lambda.function_name}"
#   retention_in_days = var.log_group_retention_days
#   kms_key_id        = var.kms_key_id

#   tags = {
#     Name        = "${var.refresher_lambda.function_name}-logs"
#   }
# }