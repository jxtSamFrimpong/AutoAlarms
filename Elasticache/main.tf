resource "aws_lambda_function" "elasticache_alarm_manager" {
  function_name    = var.elasticache_alarm_manager.function_name #"elasticache-alarm-manager"
  handler          = var.elasticache_alarm_manager.handler #"alarm_manager.lambda_handler"
  runtime          = var.elasticache_alarm_manager.runtime  #"python3.12"
  filename         = data.archive_file.elasticache_alarm_zip.output_path
  source_code_hash = data.archive_file.elasticache_alarm_zip.output_base64sha256
  role             = aws_iam_role.lambda_role.arn
  timeout          = var.elasticache_alarm_manager.timeout 
  memory_size      = var.elasticache_alarm_manager.memory_size

  tracing_config {
    mode = "Active"
  }

  environment {
    variables = {
      # The ALARM_CONFIGS variable is a JSON string of all the alarm definitions.
      ALARM_CONFIGS     = jsonencode(var.alarm_configs)
      ALARM_ACTIONS     = join(",", var.alarm_actions)
      OK_ACTIONS        = join(",", var.ok_actions)
      ACCOUNT_NAME      = var.account_name
      TEAMS_WEBHOOK_URL = var.teams_webhook_url
      # The function name itself, so the refresh flow can invoke it.
      LAMBDA_INVOKE_FUNCTION_NAME = var.elasticache_alarm_manager.function_name
      LOG_LEVEL                   = "INFO"
    }
  }
}

# Creates the zip file for the lambda function
data "archive_file" "elasticache_alarm_zip" {
  type        = "zip"
  output_path = "${path.module}/Lambda/elasticache_auto_alarm_system.zip"
  source_dir  = "${path.module}/Lambda"
}

# --- IAM Role and Policy for the Lambda Function ---
resource "aws_iam_role" "lambda_role" {
  name = var.elasticache_alarm_manager.iam_role_name #"elasticache-alarm-manager-lambda-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      },
    ]
  })
}

resource "aws_iam_policy" "lambda_policy" {
  name        = var.elasticache_alarm_manager.iam_policy_name #"elasticache-alarm-manager-lambda-policy"
  description = "IAM policy for the ElastiCache alarm manager Lambda function"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      # CloudWatch Logs permissions
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        # Resource = "arn:aws:logs:*:*:*"
        Resource = aws_cloudwatch_log_group.elasticache_alarm_manager_log_group.arn
      },
      # CloudWatch Alarms permissions
      {
        Effect   = "Allow"
        Action   = ["cloudwatch:PutMetricAlarm", "cloudwatch:DeleteAlarms", "cloudwatch:DescribeAlarms"]
        Resource = "*"
      },
      # ElastiCache read-only permissions
      {
        Effect   = "Allow"
        Action   = ["elasticache:DescribeCacheClusters", "elasticache:DescribeReplicationGroups"]
        Resource = "*"
      },
      # EventBridge permissions for retry scheduling
      {
        Effect   = "Allow"
        Action   = ["events:PutRule", "events:PutTargets", "events:RemoveTargets", "events:DeleteRule"]
        Resource = "*"
      },
      # Lambda Invoke permissions (for the refresh flow)
      {
        Effect   = "Allow"
        Action   = ["lambda:InvokeFunction"]
        Resource = "arn:aws:lambda:*:*:function:${var.elasticache_alarm_manager.function_name}"
      },
      # Permissions to send messages to MS Teams (webhook)
      # No specific IAM policy is needed for an external HTTP call, but for other integrations (e.g. SNS) this would be the place.
    ]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_role_attachment" {
  role       = aws_iam_role.lambda_role.name
  policy_arn = aws_iam_policy.lambda_policy.arn
}

# --- EventBridge Rules and Targets ---

# 1. Rule for ElastiCache Creation events
resource "aws_cloudwatch_event_rule" "elasticache_create_rule" {
  name        = var.creation_event.name #"elasticache-creation-event"
  description = "Triggers when an ElastiCache cluster is created"
  event_pattern = jsonencode({
    "source" : ["aws.elasticache"],
    "detail-type" : ["AWS API Call via CloudTrail"],
    "detail" : {
      "eventName" : ["CreateCacheCluster", "CreateReplicationGroup"]
    }
  })
}

resource "aws_cloudwatch_event_target" "elasticache_create_target" {
  rule = aws_cloudwatch_event_rule.elasticache_create_rule.name
  arn  = aws_lambda_function.elasticache_alarm_manager.arn
}

# 2. Rule for ElastiCache Deletion events
resource "aws_cloudwatch_event_rule" "elasticache_delete_rule" {
  name        = var.deletion_event.name
  description = "Triggers when an ElastiCache cluster is deleted"
  event_pattern = jsonencode({
    "source" : ["aws.elasticache"],
    "detail-type" : ["AWS API Call via CloudTrail"],
    "detail" : {
      "eventName" : ["DeleteCacheCluster", "DeleteReplicationGroup"]
    }
  })
}

resource "aws_cloudwatch_event_target" "elasticache_delete_target" {
  rule = aws_cloudwatch_event_rule.elasticache_delete_rule.name
  arn  = aws_lambda_function.elasticache_alarm_manager.arn
}

# 3. Rule for Weekly Refresh schedule
resource "aws_cloudwatch_event_rule" "elasticache_refresh_rule" {
  name                = var.refresh_event.name #"elasticache-refresh-schedule"
  description         = "Triggers a refresh of all ElastiCache alarms weekly"
  schedule_expression = var.refresh_event.schedule_expression # Every Monday at midnight UTC
}

resource "aws_cloudwatch_event_target" "elasticache_refresh_target" {
  rule = aws_cloudwatch_event_rule.elasticache_refresh_rule.name
  arn  = aws_lambda_function.elasticache_alarm_manager.arn
}

# --- Lambda Permission for EventBridge to invoke it ---
resource "aws_lambda_permission" "allow_eventbridge_create" {
  statement_id  = "AllowExecutionFromEventBridgeCreate"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.elasticache_alarm_manager.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.elasticache_create_rule.arn
}

resource "aws_lambda_permission" "allow_eventbridge_delete" {
  statement_id  = "AllowExecutionFromEventBridgeDelete"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.elasticache_alarm_manager.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.elasticache_delete_rule.arn
}

resource "aws_lambda_permission" "allow_eventbridge_refresh" {
  statement_id  = "AllowExecutionFromEventBridgeRefresh"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.elasticache_alarm_manager.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.elasticache_refresh_rule.arn
}

# --- CloudWatch Log Group for the Lambda Function ---
resource "aws_cloudwatch_log_group" "elasticache_alarm_manager_log_group" {
  name              = "/aws/lambda/${var.elasticache_alarm_manager.function_name}"
  retention_in_days = var.log_group_retention_days
  kms_key_id        = var.kms_key_id
}