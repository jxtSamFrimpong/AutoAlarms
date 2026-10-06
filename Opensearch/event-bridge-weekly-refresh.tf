resource "aws_cloudwatch_event_rule" "opensearch_weekly_refresh_rule" {
  name                = var.eventbridge_refresh_rule.name
  description         = "Triggers Lambda weekly to refresh CloudWatch alarms for all OpenSearch domains"
  schedule_expression = var.eventbridge_refresh_rule.cron
  # schedule_expression = "cron(*/2 * * * ? *)"
}

resource "aws_cloudwatch_event_target" "opensearch_refresh_lambda_target" {
  rule      = aws_cloudwatch_event_rule.opensearch_weekly_refresh_rule.name
  arn       = aws_lambda_function.refresh_alarms_lambda.arn
  # No input transformer needed here, as the refresh lambda will discover domains
}

resource "aws_lambda_permission" "allow_eventbridge_to_refresh_lambda" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.refresh_alarms_lambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.opensearch_weekly_refresh_rule.arn
}
