data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}
data "aws_region" "current" {}

locals {
  account   = data.aws_caller_identity.current.account_id
  partition = data.aws_partition.current.partition
  home      = data.aws_region.current.region

  # The config files are the single source of truth, also for what must be deployed.
  config        = yamldecode(file("${var.config_dir}/autoalarms.yaml"))
  config_files  = fileset(var.config_dir, "*.{yaml,yml}")
  alarm_prefix  = try(local.config.alarm_prefix, "autoalarms")
  schedule      = try(local.config.refresh.schedule, "cron(0 3 ? * SUN *)")
  other_regions = setsubtract(toset(local.config.regions), [local.home])

  package = coalesce(var.package, "${path.module}/autoalarms.zip")
  timeout = 300
}

# --- Configuration ---------------------------------------------------------------------------

resource "aws_s3_bucket" "config" {
  bucket_prefix = "${var.name}-config-"
  force_destroy = true # It only holds copies of the files in config_dir.
  tags          = var.tags
}

resource "aws_s3_bucket_public_access_block" "config" {
  bucket                  = aws_s3_bucket.config.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "config" {
  bucket = aws_s3_bucket.config.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_notification" "config" {
  bucket      = aws_s3_bucket.config.id
  eventbridge = true
}

resource "aws_s3_object" "config" {
  for_each = local.config_files

  bucket      = aws_s3_bucket.config.id
  key         = each.value
  source      = "${var.config_dir}/${each.value}"
  source_hash = filemd5("${var.config_dir}/${each.value}")

  # Uploading starts the first run, so everything that run needs must exist already.
  depends_on = [
    aws_s3_bucket_notification.config,
    aws_cloudwatch_event_target.queue,
    aws_sqs_queue_policy.queue,
    aws_lambda_event_source_mapping.queue,
    aws_iam_role_policy.function,
  ]
}

# --- Queue -----------------------------------------------------------------------------------

resource "aws_sqs_queue" "dead_letters" {
  name                      = "${var.name}-dead-letters"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true
  tags                      = var.tags
}

resource "aws_sqs_queue" "queue" {
  name                       = var.name
  visibility_timeout_seconds = local.timeout * 6
  sqs_managed_sse_enabled    = true
  tags                       = var.tags

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dead_letters.arn
    maxReceiveCount     = 5
  })
}

resource "aws_sqs_queue_policy" "queue" {
  queue_url = aws_sqs_queue.queue.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "events.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.queue.arn
      Condition = { ArnEquals = { "aws:SourceArn" = [for r in aws_cloudwatch_event_rule.home : r.arn] } }
    }]
  })
}

resource "aws_cloudwatch_metric_alarm" "dead_letters" {
  alarm_name          = "${var.name}-dead-letters"
  alarm_description   = "AutoAlarms gave up on some work. Look in the dead letter queue and the function's log."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.dead_letters.name }
  statistic           = "Maximum"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  period              = 300
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = var.failure_actions
  tags                = var.tags
}

# --- Function --------------------------------------------------------------------------------

resource "aws_cloudwatch_log_group" "function" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = var.log_retention_days
  tags              = var.tags
}

resource "aws_lambda_function" "function" {
  function_name    = var.name
  description      = "Keeps CloudWatch alarms in step with your resources."
  role             = aws_iam_role.function.arn
  filename         = local.package
  source_code_hash = filebase64sha256(local.package)
  handler          = "autoalarms.providers.aws.worker.handler"
  runtime          = "python3.13"
  architectures    = ["arm64"]
  timeout          = local.timeout
  memory_size      = 256
  tags             = var.tags

  environment {
    variables = {
      AUTOALARMS_QUEUE_URL     = aws_sqs_queue.queue.url
      AUTOALARMS_CONFIG_BUCKET = aws_s3_bucket.config.id
      AUTOALARMS_LOG_LEVEL     = var.log_level
    }
  }

  depends_on = [aws_cloudwatch_log_group.function]
}

resource "aws_lambda_event_source_mapping" "queue" {
  event_source_arn        = aws_sqs_queue.queue.arn
  function_name           = aws_lambda_function.function.arn
  function_response_types = ["ReportBatchItemFailures"]
  batch_size              = 1 # A slow job must not make others time out and run twice.

  scaling_config {
    maximum_concurrency = 5 # Stay well inside CloudWatch's request limits.
  }

  depends_on = [aws_iam_role_policy.function]
}
