data "aws_caller_identity" "current" {}

locals {
  lambda_function_name = var.function.name
  teams_webhook_url    = var.notifications["WEBHOOK_URL"]
  notification_platform = var.notifications["PLATFORM"]
  aws_region           = var.region
  aws_account_id       = data.aws_caller_identity.current.account_id
}