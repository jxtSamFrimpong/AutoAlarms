resource "aws_cloudwatch_event_rule" "ec2_termination_rule" {
  name        = var.ec2_termination_rule.name
  description = "Triggered when an EC2 instance is terminated."
  event_pattern = jsonencode({
    "source": ["ec2.amazonaws.com", "aws.ec2"],
    "detail-type": ["EC2 Instance State-change Notification"],
    "detail": {
      "state": ["terminated"]
    }
  })
}

resource "aws_cloudwatch_event_target" "lambda_target_deletion" {
  rule      = aws_cloudwatch_event_rule.ec2_termination_rule.name
  # arn       = aws_lambda_function.alarm_deleter.arn
  arn = module.hubtel_lambda_module_deleter.lambda_function_arn
}

resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = module.hubtel_lambda_module_deleter.lambda_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.ec2_termination_rule.arn
}

# resource "aws_lambda_function" "alarm_deleter" {
#     filename = data.archive_file.cloudwatch_agent_installer_lambda.output_path
#   source_code_hash = data.archive_file.cloudwatch_agent_installer_lambda.output_base64sha256
#   function_name    = var.delete_lambda.function_name
#   role             = aws_iam_role.cloudwatch_agent_installer_role.arn
#   handler          = var.delete_lambda.handler
#   runtime          = var.delete_lambda.runtime
#   timeout          = var.delete_lambda.timeout
#   memory_size = var.delete_lambda.memory_size
#     kms_key_arn      = var.kms_key_id


#     tracing_config {
#     mode = "Active"
#     }

#     logging_config {
#       log_format = "JSON"
#       log_group  = aws_cloudwatch_log_group.delete_lambda.name
#     }
  
#   # Environment variables for the Teams webhook and SSM parameter names
#   environment {
#     variables = {
#     }
#   }
# }

module "hubtel_lambda_module_deleter" {
  source  = "spacelift.io/hubtel/hubtel_lambda_module/default"
  version = "1.1.0"

  # Required inputs
  account_name          = var.creation_lambda.account_name
  code_source_directory = "${path.module}/Lambda"
  dlq_name = var.dlq_name
  function_name         = var.delete_lambda.function_name
  handler = var.delete_lambda.handler
  memory_size = var.delete_lambda.memory_size
  lambda_timeout = var.delete_lambda.timeout
  environment_variables = {
  }

  lambda_s3_key         = var.lambda_s3_key
  private_subnet_ids    = var.subnets
  region                = var.region
  vpc_id                = var.vpc_id
}

resource "aws_iam_role_policy_attachment" "cloudwatch_agent_installer_attachment_deleter" {
  # role       = aws_iam_role.cloudwatch_agent_installer_role.name
  role = element(split("/", module.hubtel_lambda_module_deleter.role_arn), length(split("/", module.hubtel_lambda_module.role_arn)) - 1)
  policy_arn = aws_iam_policy.cloudwatch_agent_installer_policy.arn
}