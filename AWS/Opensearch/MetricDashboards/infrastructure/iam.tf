resource "aws_iam_role" "lambda_execution_role" {
  name        = "opensearch-dashboard-updater-role"
  description = "Least-privilege role for OpenSearch dashboard auto-updater"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
}

resource "aws_iam_role_policy" "lambda_policy" {
  name   = "OpenSearchDashboardUpdaterPolicy"
  role   = aws_iam_role.lambda_execution_role.id
  policy = file("${path.module}/lambda_role_policy.json")
}
