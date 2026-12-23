# ============================================================================
# EventBridge Rules and Targets for RDS Auto-Alarms
# ============================================================================

# -----------------------------------------------------------------------------
# RDS Instance Creation Events
# -----------------------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "rds_instance_create_rule" {
  name        = "rds-instance-creation-event"
  description = "Triggers when an RDS instance is created"

  event_pattern = jsonencode({
    source      = ["aws.rds"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventName = ["CreateDBInstance"]
    }
  })

  tags = local.resource_tags
}

resource "aws_cloudwatch_event_target" "rds_instance_create_target" {
  rule = aws_cloudwatch_event_rule.rds_instance_create_rule.name
  arn  = module.hubtel_lambda_module_creation.lambda_function_arn
}

resource "aws_lambda_permission" "allow_eventbridge_instance_create" {
  statement_id  = "AllowExecutionFromEventBridgeInstanceCreate"
  action        = "lambda:InvokeFunction"
  function_name = module.hubtel_lambda_module_creation.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.rds_instance_create_rule.arn
}

# -----------------------------------------------------------------------------
# RDS Cluster Creation Events
# -----------------------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "rds_cluster_create_rule" {
  name        = "rds-cluster-creation-event"
  description = "Triggers when an RDS cluster is created"

  event_pattern = jsonencode({
    source      = ["aws.rds"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventName = ["CreateDBCluster"]
    }
  })

  tags = local.resource_tags
}

resource "aws_cloudwatch_event_target" "rds_cluster_create_target" {
  rule = aws_cloudwatch_event_rule.rds_cluster_create_rule.name
  arn  = module.hubtel_lambda_module_creation.lambda_function_arn
}

resource "aws_lambda_permission" "allow_eventbridge_cluster_create" {
  statement_id  = "AllowExecutionFromEventBridgeClusterCreate"
  action        = "lambda:InvokeFunction"
  function_name = module.hubtel_lambda_module_creation.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.rds_cluster_create_rule.arn
}

# -----------------------------------------------------------------------------
# RDS Instance Deletion Events
# -----------------------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "rds_instance_delete_rule" {
  name        = "rds-instance-deletion-event"
  description = "Triggers when an RDS instance is deleted"

  event_pattern = jsonencode({
    source      = ["aws.rds"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventName = ["DeleteDBInstance"]
    }
  })

  tags = local.resource_tags
}

resource "aws_cloudwatch_event_target" "rds_instance_delete_target" {
  rule = aws_cloudwatch_event_rule.rds_instance_delete_rule.name
  arn  = module.hubtel_lambda_module_deletion.lambda_function_arn
}

resource "aws_lambda_permission" "allow_eventbridge_instance_delete" {
  statement_id  = "AllowExecutionFromEventBridgeInstanceDelete"
  action        = "lambda:InvokeFunction"
  function_name = module.hubtel_lambda_module_deletion.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.rds_instance_delete_rule.arn
}

# -----------------------------------------------------------------------------
# RDS Cluster Deletion Events
# -----------------------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "rds_cluster_delete_rule" {
  name        = "rds-cluster-deletion-event"
  description = "Triggers when an RDS cluster is deleted"

  event_pattern = jsonencode({
    source      = ["aws.rds"]
    detail-type = ["AWS API Call via CloudTrail"]
    detail = {
      eventName = ["DeleteDBCluster"]
    }
  })

  tags = local.resource_tags
}

resource "aws_cloudwatch_event_target" "rds_cluster_delete_target" {
  rule = aws_cloudwatch_event_rule.rds_cluster_delete_rule.name
  arn  = module.hubtel_lambda_module_deletion.lambda_function_arn
}

resource "aws_lambda_permission" "allow_eventbridge_cluster_delete" {
  statement_id  = "AllowExecutionFromEventBridgeClusterDelete"
  action        = "lambda:InvokeFunction"
  function_name = module.hubtel_lambda_module_deletion.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.rds_cluster_delete_rule.arn
}

# -----------------------------------------------------------------------------
# Scheduled Refresh Events
# -----------------------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "rds_refresh_schedule" {
  name                = "rds-alarms-refresh-schedule"
  description         = "Triggers periodic refresh of RDS alarms"
  schedule_expression = var.refresh_lambda.schedule_expression

  tags = local.resource_tags
}

resource "aws_cloudwatch_event_target" "rds_refresh_target" {
  rule = aws_cloudwatch_event_rule.rds_refresh_schedule.name
  arn  = module.hubtel_lambda_module_refresh.lambda_function_arn
}

resource "aws_lambda_permission" "allow_eventbridge_refresh" {
  statement_id  = "AllowExecutionFromEventBridgeRefresh"
  action        = "lambda:InvokeFunction"
  function_name = module.hubtel_lambda_module_refresh.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.rds_refresh_schedule.arn
}
