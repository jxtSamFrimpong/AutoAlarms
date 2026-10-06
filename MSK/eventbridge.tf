# # --- EventBridge Rules and Targets ---
# # Rule for MSK cluster creation events.
# resource "aws_cloudwatch_event_rule" "msk_creation_rule" {
#   name        = "${var.creation_lambda.function_name}-rule"
#   description = "Triggers on MSK cluster creation."

#   event_pattern = jsonencode({
#     "source"      = ["aws.kafka-cluster", "aws.kafka", "aws.msk"],
#     "detail-type" = ["MSK Cluster State Change"],
#     "detail" = {
#       "eventSource" = ["kafka-cluster.amazonaws.com", "kafka.amazonaws.com"],
#       # "eventName"   = ["CreateCluster"]
#       "state": [
#         "ACTIVE"
#       ]
#     }
#   })
# }

# # Target for the creation rule.
# resource "aws_cloudwatch_event_target" "creation_target" {
#   rule      = aws_cloudwatch_event_rule.msk_creation_rule.name
#   arn       = aws_lambda_function.creation_lambda.arn
#   # input_path = "$.detail"
#   input_transformer {
#     # This transformer extracts the cluster name and formats it as expected by the Lambda function.
#     input_paths = {
#       "cluster_name" = "$.detail.clusterName"
#     }
#     input_template = <<EOF
#   {
#     "requestParameters": {
#         "clusterName": <cluster_name>
#       }
#   }
#   EOF 
#   }
# }

# Rule for MSK cluster deletion events.
resource "aws_cloudwatch_event_rule" "msk_deletion_rule" {
  name        = "${var.delete_lambda.function_name}-rule"
  description = "Triggers on MSK cluster deletion."

  event_pattern = jsonencode({
    "source"      = ["aws.kafka-cluster", "aws.kafka"],
    "detail-type" = ["AWS API Call via CloudTrail"],
    "detail" = {
      "eventSource" = ["kafka-cluster.amazonaws.com", "kafka.amazonaws.com"],
      "eventName"   = ["DeleteCluster"]
    }
  })
}

# Target for the deletion rule.
resource "aws_cloudwatch_event_target" "deletion_target" {
  rule      = aws_cloudwatch_event_rule.msk_deletion_rule.name
  arn       = aws_lambda_function.delete_lambda.arn
  input_path = "$.detail"
}

# Rule for scheduled weekly refresh.
resource "aws_cloudwatch_event_rule" "msk_refresh_schedule" {
  name                = "${var.refresh_lambda.function_name}-schedule"
  description         = "Triggers a weekly refresh of MSK alarms."
  schedule_expression = var.refresh_lambda.schedule_expression
  
}

# Target for the refresh schedule.
resource "aws_cloudwatch_event_target" "refresh_target" {
  rule      = aws_cloudwatch_event_rule.msk_refresh_schedule.name
  arn       = aws_lambda_function.refresh_lambda.arn
}

# # --- Lambda Permissions for EventBridge ---
# # Grants EventBridge permission to invoke the creation Lambda.
# resource "aws_lambda_permission" "allow_creation_rule" {
#   statement_id  = "AllowExecutionFromEventBridge"
#   action        = "lambda:InvokeFunction"
#   function_name = aws_lambda_function.creation_lambda.function_name
#   principal     = "events.amazonaws.com"
#   source_arn    = aws_cloudwatch_event_rule.msk_creation_rule.arn
# }

# Grants EventBridge permission to invoke the deletion Lambda.
resource "aws_lambda_permission" "allow_deletion_rule" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.delete_lambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.msk_deletion_rule.arn
}

# Grants EventBridge permission to invoke the refresh Lambda.
resource "aws_lambda_permission" "allow_refresh_rule" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.refresh_lambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.msk_refresh_schedule.arn
}