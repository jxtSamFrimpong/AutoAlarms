# ============================================================================
# CloudWatch Log Groups for Lambda Functions (commented out - using hubtel_lambda_module)
# ============================================================================

# resource "aws_cloudwatch_log_group" "creation_lambda" {
#   name              = "/aws/lambda/${var.creation_lambda.function_name}"
#   retention_in_days = var.log_group_retention_days
#   kms_key_id        = var.kms_key_id

#   tags = var.default_tags
# }

# resource "aws_cloudwatch_log_group" "delete_lambda" {
#   name              = "/aws/lambda/${var.delete_lambda.function_name}"
#   retention_in_days = var.log_group_retention_days
#   kms_key_id        = var.kms_key_id

#   tags = var.default_tags
# }

# resource "aws_cloudwatch_log_group" "refresh_lambda" {
#   name              = "/aws/lambda/${var.refresh_lambda.function_name}"
#   retention_in_days = var.log_group_retention_days
#   kms_key_id        = var.kms_key_id

#   tags = var.default_tags
# }
