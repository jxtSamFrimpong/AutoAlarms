# -----------------------------------------------------------------------------
# IAM Role and Policy for the Lambda function
# -----------------------------------------------------------------------------

# IAM policy that defines the permissions for the Lambda function
resource "aws_iam_policy" "cloudwatch_agent_installer_policy" {
  name        = var.iam.policy_name
  description = "IAM policy for the CloudWatch Agent Installer Lambda function"

  policy = templatefile("${path.module}/policies/cloudwatch_agent_installer_policy.json", {
    aws_region    = var.aws_region
    function_name = var.creation_lambda.function_name
  })
}

# Attach the policy to the role
resource "aws_iam_role_policy_attachment" "cloudwatch_agent_installer_attachment" {
  role       = module.creation.role_name
  policy_arn = aws_iam_policy.cloudwatch_agent_installer_policy.arn
}

module "creation" {
  source = "../../modules/lambda"

  source_dir    = "${path.module}/Lambda"
  function_name = var.creation_lambda.function_name
  handler       = var.creation_lambda.handler
  runtime       = var.creation_lambda.runtime
  memory_size   = var.creation_lambda.memory_size
  timeout       = var.creation_lambda.timeout
  environment_variables = {
    TEAMS_WEBHOOK_URL            = var.teams_webhook_url
    LINUX_CW_CONFIG_PARAM_NAME   = var.creation_lambda.LINUX_CW_CONFIG_PARAM_NAME
    WINDOWS_CW_CONFIG_PARAM_NAME = var.creation_lambda.WINDOWS_CW_CONFIG_PARAM_NAME
    CURRENT_AWS_REGION           = var.aws_region
    ALARM_SNS_TOPIC_ARN          = var.alarm_actions
    ACCOUNT_NAME                 = var.account_name
    DD_API_KEY                   = var.DD_API_KEY
    DD_SITE                      = var.DD_SITE
    FORCE_INSTALL                = var.force_install
    # Monitoring exclusion filters
    DATADOG_EXCLUSION_TAGS = var.datadog_exclusion_tags
    ALARM_EXCLUSION_TAGS   = var.alarm_exclusion_tags
  }

  dead_letter_target_arn = var.dead_letter_target_arn
  subnet_ids             = var.subnet_ids
  security_group_ids     = var.security_group_ids
  kms_key_arn            = var.kms_key_id
  log_retention_days     = var.log_group_retention_days
  tags                   = var.default_tags
}

# EventBridge rule to trigger the Lambda on EC2 state change to 'running'
resource "aws_cloudwatch_event_rule" "ec2_running_state_rule" {
  name        = var.ec2_running_state_rule.name
  description = "Trigger on EC2 instance state change to running"

  event_pattern = jsonencode({
    "source"      = ["aws.ec2"],
    "detail-type" = ["EC2 Instance State-change Notification"],
    "detail" = {
      "state" = ["running"]
    }
  })
}

# EventBridge target to invoke the Lambda function
resource "aws_cloudwatch_event_target" "lambda_target" {
  rule      = aws_cloudwatch_event_rule.ec2_running_state_rule.name
  target_id = "cloudwatch-agent-installer"
  arn       = module.creation.lambda_function_arn
}

# Permission for the EventBridge rule to invoke the Lambda function
resource "aws_lambda_permission" "allow_eventbridge_to_call_lambda" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = module.creation.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.ec2_running_state_rule.arn
}
