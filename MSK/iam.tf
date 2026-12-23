# --- IAM Role and Policies for Lambda Functions ---
# An IAM role that all three Lambda functions will assume.
resource "aws_iam_role" "msk_alarm_lambda_role" {
  name = var.creation_lambda.iam_role_name

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
}

# IAM Policy for the Creation Lambda
# This policy grants permissions to read MSK cluster info and create CloudWatch alarms.
resource "aws_iam_role_policy" "creation_lambda_policy" {
  name = var.creation_lambda.iam_policy_name
  role = aws_iam_role.msk_alarm_lambda_role.id
  policy = file("${path.module}/Lambda/policy.json")
  # policy = jsonencode({
  #   Version = "2012-10-17"
  #   Statement = [
  #     {
  #       Sid = "ReadMskClusterInfo"
  #       Effect = "Allow"
  #       Action = [
  #         "kafka:ListClusters",
  #         "kafka:ListNodes",
  #       ]
  #       Resource = "*"
  #     },
  #     {
  #       Sid = "CreateCloudWatchAlarms"
  #       Effect = "Allow"
  #       Action = [
  #         "cloudwatch:PutMetricAlarm",
  #       ]
  #       # Resource = "arn:aws:cloudwatch:*:*:alarm:*"
  #       Resource = "*"
  #     },
  #     {
  #       Sid = "GetAccountId"
  #       Effect = "Allow"
  #       Action = "sts:GetCallerIdentity"
  #       Resource = "*"
  #     },
  #     {
  #       Sid = "AllowSnsAndLambdaActions"
  #       Effect = "Allow"
  #       Action = [
  #         "sns:Publish",
  #         "lambda:InvokeFunction",
  #       ]
  #       Resource = "*"
  #     }
  #   ]
  # })
}

# # IAM Policy for the Deletion Lambda
# # This policy grants permissions to describe and delete CloudWatch alarms.
# resource "aws_iam_role_policy" "deletion_lambda_policy" {
#   name = "deletion_msk_autoalarm_lambda_policy"
#   role = aws_iam_role.msk_alarm_lambda_role.id

#   policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [
#       {
#         Sid = "ManageCloudWatchAlarms"
#         Effect = "Allow"
#         Action = [
#           "cloudwatch:DescribeAlarms",
#           "cloudwatch:DeleteAlarms",
#         ]
#         Resource = "*"
#       }
#     ]
#   })
# }

# # IAM Policy for the Refresh Lambda
# # This policy grants permissions to list MSK clusters and invoke the creation lambda.
# resource "aws_iam_role_policy" "refresh_lambda_policy" {
#   name = var.refresh_lambda.iam_policy_name
#   role = aws_iam_role.msk_alarm_lambda_role.id

#   policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [
#       {
#         Sid = "ListMskClusters"
#         Effect = "Allow"
#         Action = "kafka:ListClusters"
#         Resource = "*"
#       },
#       {
#         Sid = "InvokeCreationLambda"
#         Effect = "Allow"
#         Action = "lambda:InvokeFunction"
#         Resource = aws_lambda_function.creation_lambda.arn
#       }
#     ]
#   })
# }

# Attach the basic execution role for CloudWatch Logs
resource "aws_iam_role_policy_attachment" "lambda_basic_execution_role" {
  role       = aws_iam_role.msk_alarm_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}