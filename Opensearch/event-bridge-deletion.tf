resource "aws_cloudwatch_event_rule" "opensearch_domain_deletion_rule" {
  name        = var.eventbridge_deletion_rule.name
  description = "Triggers Lambda to delete CloudWatch alarms for deleted OpenSearch domains"

  event_pattern = jsonencode({
    "source": ["aws.opensearch", "aws.es"],
    "detail-type": ["AWS API Call via CloudTrail"],
    "detail": {
      "eventSource": ["opensearch.amazonaws.com", "es.amazonaws.com"],
      "eventName": ["DeleteDomain"]
    }
  })
}

resource "aws_cloudwatch_event_target" "opensearch_deletion_lambda_target" {
  rule      = aws_cloudwatch_event_rule.opensearch_domain_deletion_rule.name
  arn       = aws_lambda_function.delete_alarms_lambda.arn
  # Removed input_path as it conflicts with input_transformer

  # This input transformer extracts the domain name from the event detail
  input_transformer {
    input_paths = {
      "domainName" = "$.detail.requestParameters.domainName"
    }
    input_template = <<EOF
  {
    "domainName": <domainName>
  }
  EOF
  }
}

resource "aws_lambda_permission" "allow_eventbridge_to_delete_lambda" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.delete_alarms_lambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.opensearch_domain_deletion_rule.arn
}
