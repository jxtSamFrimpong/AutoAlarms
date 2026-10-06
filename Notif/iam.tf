# IAM Role for the Lambda function
resource "aws_iam_role" "lambda_execution_role" {
  name = "${var.function.name}-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Action = "sts:AssumeRole",
        Effect = "Allow",
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
  tags = {
    Name = "${var.function.name}-role"
  }
}

# IAM Policy for the Lambda function
resource "aws_iam_role_policy" "lambda_logging_policy" {
  name = "${var.function.name}-logging-policy"
  role = aws_iam_role.lambda_execution_role.id

  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ],
        Effect = "Allow",
        # Resource = "arn:aws:logs:*:*:*"
        Resource = aws_cloudwatch_log_group.notifier_lambda.arn
      }
    ]
  })
}