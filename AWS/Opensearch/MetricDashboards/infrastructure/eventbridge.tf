resource "aws_cloudwatch_event_rule" "lifecycle_rule" {
  name        = "opensearch-dashboard-updater-lifecycle"
  description = "Trigger dashboard update on OpenSearch domain changes"
  state       = "ENABLED"

  event_pattern = jsonencode({
    source      = ["aws.es", "aws.opensearch"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventSource = ["es.amazonaws.com", "opensearch.amazonaws.com"]
      eventName   = ["CreateDomain", "DeleteDomain", "UpdateDomainConfig"]
    }
  })
}

resource "aws_cloudwatch_event_target" "lifecycle_target" {
  rule      = aws_cloudwatch_event_rule.lifecycle_rule.name
  target_id = "DashboardUpdaterTarget"
  arn       = aws_lambda_function.dashboard_updater.arn
}

resource "aws_lambda_permission" "allow_lifecycle_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridgeLifecycle"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.dashboard_updater.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.lifecycle_rule.arn
}

resource "aws_cloudwatch_event_rule" "scheduled_rule" {
  name                = "opensearch-dashboard-updater-scheduled"
  description         = "Hourly convergence safety net for dashboard consistency"
  state               = "ENABLED"
  schedule_expression = var.schedule_cron
}

resource "aws_cloudwatch_event_target" "scheduled_target" {
  rule      = aws_cloudwatch_event_rule.scheduled_rule.name
  target_id = "DashboardUpdaterScheduledTarget"
  arn       = aws_lambda_function.dashboard_updater.arn
}

resource "aws_lambda_permission" "allow_scheduled_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridgeScheduled"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.dashboard_updater.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.scheduled_rule.arn
}
