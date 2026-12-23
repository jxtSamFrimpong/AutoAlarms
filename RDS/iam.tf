# ============================================================================
# IAM Role and Policies for RDS Auto-Alarms Lambda Functions
# ============================================================================

# IAM Policy for Lambda functions
resource "aws_iam_policy" "rds_alarm_lambda_policy" {
  name        = "rds-autoalarms-lambda-policy"
  description = "IAM policy for RDS auto-alarms Lambda functions"

  policy = templatefile("${path.module}/policies/rds_autoalarms_lambda_policy.json", {
    aws_region           = var.region
    creation_lambda_name = var.creation_lambda.function_name
    deletion_lambda_name = var.delete_lambda.function_name
    refresh_lambda_name  = var.refresh_lambda.function_name
  })

  tags = local.resource_tags
}

# Attach policy to creation Lambda role
resource "aws_iam_role_policy_attachment" "rds_alarm_lambda_attachment_creation" {
  role       = module.creation.role_name
  policy_arn = aws_iam_policy.rds_alarm_lambda_policy.arn
}

# Attach policy to deletion Lambda role
resource "aws_iam_role_policy_attachment" "rds_alarm_lambda_attachment_deletion" {
  role       = module.deletion.role_name
  policy_arn = aws_iam_policy.rds_alarm_lambda_policy.arn
}

# Attach policy to refresh Lambda role
resource "aws_iam_role_policy_attachment" "rds_alarm_lambda_attachment_refresh" {
  role       = module.refresh.role_name
  policy_arn = aws_iam_policy.rds_alarm_lambda_policy.arn
}
