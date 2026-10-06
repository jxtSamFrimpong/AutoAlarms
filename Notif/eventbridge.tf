# EventBridge rule for alarm creation
resource "aws_cloudwatch_event_rule" "alarm_created_rule" {
  name        = var.alarm_created_rule.name
  description = "Triggers on CloudWatch alarm creation"

  event_pattern = jsonencode({
    "source": ["aws.monitoring"],
    "detail-type": ["AWS API Call via CloudTrail"],
    "detail": {
      "eventSource": ["monitoring.amazonaws.com"],
      "eventName": ["PutMetricAlarm"]
    }
  })
}

# EventBridge rule for alarm deletion
resource "aws_cloudwatch_event_rule" "alarm_deleted_rule" {
  name        = var.alarm_deleted_rule.name
  description = "Triggers on CloudWatch alarm deletion"

  event_pattern = jsonencode({
    "source": ["aws.monitoring"],
    "detail-type": ["AWS API Call via CloudTrail"],
    "detail": {
      "eventSource": ["monitoring.amazonaws.com"],
      "eventName": ["DeleteAlarms"]
    }
  })
}

# EventBridge target for the alarm creation rule
resource "aws_cloudwatch_event_target" "alarm_created_target" {
  rule      = aws_cloudwatch_event_rule.alarm_created_rule.name
  target_id = "alarm-created-lambda"
  arn       = aws_lambda_function.notifier_lambda.arn
}

# EventBridge target for the alarm deletion rule
resource "aws_cloudwatch_event_target" "alarm_deleted_target" {
  rule      = aws_cloudwatch_event_rule.alarm_deleted_rule.name
  target_id = "alarm-deleted-lambda"
  arn       = aws_lambda_function.notifier_lambda.arn
}

# Permission for EventBridge to invoke the Lambda function
resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.notifier_lambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.alarm_created_rule.arn
}

resource "aws_lambda_permission" "allow_eventbridge_delete" {
  statement_id  = "AllowExecutionFromEventBridgeDelete"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.notifier_lambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.alarm_deleted_rule.arn
}