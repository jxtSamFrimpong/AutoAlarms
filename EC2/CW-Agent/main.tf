# -----------------------------------------------------------------------------
# IAM Role and Policy for the Lambda function
# -----------------------------------------------------------------------------

# # IAM role for the Lambda function to allow it to be assumed by the Lambda service
# resource "aws_iam_role" "cloudwatch_agent_installer_role" {
#   name = var.iam.role_name

#   assume_role_policy = jsonencode({
#     Version = "2012-10-17",
#     Statement = [{
#       Action = "sts:AssumeRole",
#       Effect = "Allow",
#       Principal = {
#         Service = "lambda.amazonaws.com"
#       }
#     }]
#   })
# }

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
  # role       = aws_iam_role.cloudwatch_agent_installer_role.name
  role = element(split("/", module.hubtel_lambda_module.role_arn), length(split("/", module.hubtel_lambda_module.role_arn)) - 1)
  policy_arn = aws_iam_policy.cloudwatch_agent_installer_policy.arn
}

# # -----------------------------------------------------------------------------
# # AWS Lambda Function
# # -----------------------------------------------------------------------------
# data "archive_file" "cloudwatch_agent_installer_lambda" {
#   type        = "zip"
#   source_dir = "${path.module}/Lambda"  # Path to your Lambda function code
#   output_path = "${path.module}/Lambda/cwagent.zip"  # Output zip file for the Lambda function
# }


# # Create the Lambda function
# resource "aws_lambda_function" "cloudwatch_agent_installer_lambda" {
#     filename = data.archive_file.cloudwatch_agent_installer_lambda.output_path
#   source_code_hash = data.archive_file.cloudwatch_agent_installer_lambda.output_base64sha256
#   function_name    = var.creation_lambda.function_name
#   role             = aws_iam_role.cloudwatch_agent_installer_role.arn
#   handler          = var.creation_lambda.handler
#   runtime          = var.creation_lambda.runtime
#   timeout          = var.creation_lambda.timeout
#   memory_size = var.creation_lambda.memory_size
#     kms_key_arn      = var.kms_key_id


#     tracing_config {
#     mode = "Active"
#     }

#     logging_config {
#       log_format = "JSON"
#       log_group  = aws_cloudwatch_log_group.cloudwatch_agent_installer_log_group.name
#     }
  
#   # Environment variables for the Teams webhook and SSM parameter names
#   environment {
#     variables = {
      # TEAMS_WEBHOOK_URL = var.teams_webhook_url
      # LINUX_CW_CONFIG_PARAM_NAME   = var.creation_lambda.LINUX_CW_CONFIG_PARAM_NAME
      # WINDOWS_CW_CONFIG_PARAM_NAME = var.creation_lambda.WINDOWS_CW_CONFIG_PARAM_NAME
      # CURRENT_AWS_REGION = var.aws_region
      # ALARM_SNS_TOPIC_ARN = var.alarm_actions
      # ACCOUNT_NAME = var.creation_lambda.account_name
      # # DEAD_LETTER_QUEUE_TOPIC_ARN = aws_sns_topic.dead_letter_queue_topic.arn
      # DD_API_KEY = var.DD_API_KEY
      # DD_SITE = var.DD_SITE
#     }
#   }
# }
module "hubtel_lambda_module" {
  source  = "spacelift.io/hubtel/hubtel_lambda_module/default"
  version = "1.1.0"

  # Required inputs
  account_name          = var.creation_lambda.account_name
  code_source_directory = "${path.module}/Lambda"
  dlq_name = var.dlq_name
  function_name         = var.creation_lambda.function_name
  handler = var.creation_lambda.handler
  memory_size = var.creation_lambda.memory_size
  lambda_timeout = var.creation_lambda.timeout
  environment_variables = {
          TEAMS_WEBHOOK_URL = var.teams_webhook_url
          LINUX_CW_CONFIG_PARAM_NAME   = var.creation_lambda.LINUX_CW_CONFIG_PARAM_NAME
          WINDOWS_CW_CONFIG_PARAM_NAME = var.creation_lambda.WINDOWS_CW_CONFIG_PARAM_NAME
          CURRENT_AWS_REGION = var.aws_region
          ALARM_SNS_TOPIC_ARN = var.alarm_actions
          ACCOUNT_NAME = var.creation_lambda.account_name
          # DEAD_LETTER_QUEUE_TOPIC_ARN = aws_sns_topic.dead_letter_queue_topic.arn
          DD_API_KEY = var.DD_API_KEY
          DD_SITE = var.DD_SITE
          FORCE_INSTALL = var.force_install
          # Monitoring exclusion filters
          DATADOG_EXCLUSION_TAGS = var.datadog_exclusion_tags
          ALARM_EXCLUSION_TAGS   = var.alarm_exclusion_tags
  }

  lambda_s3_key         = var.lambda_s3_key
  private_subnet_ids    = var.subnets
  region                = var.region
  vpc_id                = var.vpc_id
}

# EventBridge rule to trigger the Lambda on EC2 state change to 'running'
resource "aws_cloudwatch_event_rule" "ec2_running_state_rule" {
  name        = var.ec2_running_state_rule.name
  description = "Trigger on EC2 instance state change to running"

  event_pattern = jsonencode({
    "source"      = ["aws.ec2"],
    "detail-type" = ["EC2 Instance State-change Notification"],
    "detail"      = {
      "state" = ["running"]
    }
  })
}

# EventBridge target to invoke the Lambda function
resource "aws_cloudwatch_event_target" "lambda_target" {
  rule      = aws_cloudwatch_event_rule.ec2_running_state_rule.name
  target_id = "cloudwatch-agent-installer"
  # arn       = aws_lambda_function.cloudwatch_agent_installer_lambda.arn
  arn = module.hubtel_lambda_module.lambda_function_arn
}

# Permission for the EventBridge rule to invoke the Lambda function
resource "aws_lambda_permission" "allow_eventbridge_to_call_lambda" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  # function_name = aws_lambda_function.cloudwatch_agent_installer_lambda.function_name
  function_name = module.hubtel_lambda_module.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.ec2_running_state_rule.arn
}
