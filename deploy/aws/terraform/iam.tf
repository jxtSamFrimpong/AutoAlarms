locals {
  home_bus = "arn:${local.partition}:events:${local.home}:${local.account}:event-bus/default"

  # Secrets the config refers to, written as ssm:NAME or secretsmanager:NAME.
  references = flatten([
    for channel in values(try(local.config.channels, {})) :
    [for field in ["webhook", "bot_token"] : channel[field] if can(channel[field])]
  ])
  parameter_arns = [
    for r in local.references :
    "arn:${local.partition}:ssm:${local.home}:${local.account}:parameter/${trimprefix(trimprefix(r, "ssm:"), "/")}"
    if startswith(r, "ssm:")
  ]
  secret_arns = [
    for r in local.references :
    # Secrets Manager adds a dash and six random characters to the name.
    "arn:${local.partition}:secretsmanager:${local.home}:${local.account}:secret:${trimprefix(r, "secretsmanager:")}-??????"
    if startswith(r, "secretsmanager:")
  ]
}

resource "aws_iam_role" "function" {
  name = "${var.name}-function"
  tags = var.tags
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "function" {
  name = "autoalarms"
  role = aws_iam_role.function.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      {
        Sid    = "FindResourcesAndAlarms"
        Effect = "Allow"
        Action = [
          "cloudwatch:DescribeAlarms",
          "autoscaling:DescribeAutoScalingGroups",
          "ec2:DescribeInstanceCreditSpecifications",
          "ec2:DescribeInstanceTypes",
          "ec2:DescribeInstances",
          "cloudwatch:ListMetrics",
          "elasticache:DescribeCacheClusters",
          "elasticache:DescribeReplicationGroups",
          "elasticache:DescribeServerlessCaches",
          "elasticache:ListTagsForResource",
          "es:DescribeDomains",
          "es:ListDomainNames",
          "es:ListTags",
          "kafka:ListClustersV2",
          "kafka:ListNodes",
          "rds:DescribeDBClusters",
          "rds:DescribeDBInstances",
          "rds:DescribeDBParameters",
          "tag:GetResources",
        ]
        Resource = "*"
      },
      {
        # Even a bug cannot touch an alarm without our prefix.
        Sid    = "ManageOwnAlarms"
        Effect = "Allow"
        Action = [
          "cloudwatch:DeleteAlarms",
          "cloudwatch:ListTagsForResource",
          "cloudwatch:PutMetricAlarm",
          "cloudwatch:TagResource",
        ]
        Resource = "arn:${local.partition}:cloudwatch:*:${local.account}:alarm:${local.alarm_prefix}/*"
      },
      {
        Sid    = "UseQueue"
        Effect = "Allow"
        Action = [
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
          "sqs:ReceiveMessage",
          "sqs:SendMessage",
        ]
        Resource = aws_sqs_queue.queue.arn
      },
      {
        Sid      = "ListConfig"
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = aws_s3_bucket.config.arn
      },
      {
        Sid      = "ReadConfig"
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${aws_s3_bucket.config.arn}/*"
      },
      {
        Sid      = "WriteLogs"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.function.arn}:*"
      },
      ],
      length(local.parameter_arns) == 0 ? [] : [{
        Sid      = "ReadParameters"
        Effect   = "Allow"
        Action   = "ssm:GetParameter"
        Resource = local.parameter_arns
      }],
      length(local.secret_arns) == 0 ? [] : [{
        Sid      = "ReadSecrets"
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = local.secret_arns
      }],
      length(var.secrets_kms_key_arns) == 0 ? [] : [{
        Sid      = "DecryptSecrets"
        Effect   = "Allow"
        Action   = "kms:Decrypt"
        Resource = var.secrets_kms_key_arns
      }],
    )
  })
}

resource "aws_iam_role" "forward" {
  count = length(local.other_regions) > 0 ? 1 : 0

  name = "${var.name}-forward"
  tags = var.tags
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "events.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "forward" {
  count = length(local.other_regions) > 0 ? 1 : 0

  name = "forward"
  role = aws_iam_role.forward[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "events:PutEvents"
      Resource = local.home_bus
    }]
  })
}
