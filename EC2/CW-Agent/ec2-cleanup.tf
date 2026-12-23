resource "aws_cloudwatch_event_rule" "ec2_termination_rule" {
  name        = var.ec2_termination_rule.name
  description = "Triggered when an EC2 instance is terminated."
  event_pattern = jsonencode({
    "source" : ["ec2.amazonaws.com", "aws.ec2"],
    "detail-type" : ["EC2 Instance State-change Notification"],
    "detail" : {
      "state" : ["terminated"]
    }
  })
}

resource "aws_cloudwatch_event_target" "lambda_target_deletion" {
  rule = aws_cloudwatch_event_rule.ec2_termination_rule.name
  arn  = module.deletion.lambda_function_arn
}

resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = module.deletion.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.ec2_termination_rule.arn
}

module "deletion" {
  source = "../../modules/lambda"

  source_dir    = "${path.module}/Lambda"
  function_name = var.delete_lambda.function_name
  handler       = var.delete_lambda.handler
  runtime       = var.delete_lambda.runtime
  memory_size   = var.delete_lambda.memory_size
  timeout       = var.delete_lambda.timeout
  environment_variables = {
  }

  dead_letter_target_arn = var.dead_letter_target_arn
  subnet_ids             = var.subnet_ids
  security_group_ids     = var.security_group_ids
  kms_key_arn            = var.kms_key_id
  log_retention_days     = var.log_group_retention_days
  tags                   = var.default_tags
}

resource "aws_iam_role_policy_attachment" "cloudwatch_agent_installer_attachment_deleter" {
  role       = module.deletion.role_name
  policy_arn = aws_iam_policy.cloudwatch_agent_installer_policy.arn
}