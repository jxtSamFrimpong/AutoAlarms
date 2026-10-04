resource "aws_cloudwatch_event_rule" "lifecycle_rule" {
  name        = "rds-dashboard-updater-lifecycle"
  description = "Trigger dashboard update on RDS instance and cluster changes"
  state       = "ENABLED"

  event_pattern = jsonencode({
    source      = ["aws.rds"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventSource = ["rds.amazonaws.com"]
      eventName = [
        "CreateDBInstance",
        "DeleteDBInstance",
        "ModifyDBInstance",
        "CreateDBInstanceReadReplica",
        "CreateDBCluster",
        "DeleteDBCluster",
        "ModifyDBCluster",
        "CreateDBClusterInstance",
        "DeleteDBClusterInstance",
        "ModifyDBClusterInstance"
      ]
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
  name                = "rds-dashboard-updater-scheduled"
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
