# ============================================================================
# IAM Role and Policies for RDS Auto-Alarms Lambda Functions
# ============================================================================

# IAM Role for Lambda functions (commented out - using hubtel_lambda_module)
# resource "aws_iam_role" "rds_alarm_lambda_role" {
#   name = "rds-autoalarms-lambda-role"

#   assume_role_policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [
#       {
#         Action = "sts:AssumeRole"
#         Effect = "Allow"
#         Principal = {
#           Service = "lambda.amazonaws.com"
#         }
#       }
#     ]
#   })

#   tags = var.default_tags
# }

# IAM Policy for Lambda functions
resource "aws_iam_policy" "rds_alarm_lambda_policy" {
  name        = "hubtel${var.account_name}-rds-autoalarms-lambda-policy"
  description = "IAM policy for RDS auto-alarms Lambda functions"

  policy = templatefile("${path.module}/policies/rds_autoalarms_lambda_policy.json", {
    aws_region            = var.region
    creation_lambda_name  = var.creation_lambda.function_name
    deletion_lambda_name  = var.delete_lambda.function_name
    refresh_lambda_name   = var.refresh_lambda.function_name
  })

  tags = local.resource_tags
}

# Attach policy to creation Lambda role
resource "aws_iam_role_policy_attachment" "rds_alarm_lambda_attachment_creation" {
  role       = element(split("/", module.hubtel_lambda_module_creation.role_arn), length(split("/", module.hubtel_lambda_module_creation.role_arn)) - 1)
  policy_arn = aws_iam_policy.rds_alarm_lambda_policy.arn
}

# Attach policy to deletion Lambda role
resource "aws_iam_role_policy_attachment" "rds_alarm_lambda_attachment_deletion" {
  role       = element(split("/", module.hubtel_lambda_module_deletion.role_arn), length(split("/", module.hubtel_lambda_module_deletion.role_arn)) - 1)
  policy_arn = aws_iam_policy.rds_alarm_lambda_policy.arn
}

# Attach policy to refresh Lambda role
resource "aws_iam_role_policy_attachment" "rds_alarm_lambda_attachment_refresh" {
  role       = element(split("/", module.hubtel_lambda_module_refresh.role_arn), length(split("/", module.hubtel_lambda_module_refresh.role_arn)) - 1)
  policy_arn = aws_iam_policy.rds_alarm_lambda_policy.arn
}
