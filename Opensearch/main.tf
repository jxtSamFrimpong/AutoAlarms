# main.tf (or a new deployment.tf file) in your Opensearch/ directory

# --- Create IAM Roles for Lambda Functions ---
resource "aws_iam_role" "create_alarms_lambda_role" {
  name = "create-alarms-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Action = "sts:AssumeRole",
        Effect = "Allow",
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "create_alarms_lambda_policy" {
  name   = "create-alarms-lambda-policy"
  role   = aws_iam_role.create_alarms_lambda_role.id
  policy = file("${path.module}/Lambda/create_alarms_lambda/lambda_policy.json")
}

resource "aws_iam_role" "delete_alarms_lambda_role" {
  name = "delete-alarms-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Action = "sts:AssumeRole",
        Effect = "Allow",
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "delete_alarms_lambda_policy" {
  name   = "delete-alarms-lambda-policy"
  role   = aws_iam_role.delete_alarms_lambda_role.id
  policy = file("${path.module}/Lambda/delete_alarms_lambda/lambda_policy.json")
}

resource "aws_iam_role" "refresh_alarms_lambda_role" {
  name = "refresh-alarms-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Action = "sts:AssumeRole",
        Effect = "Allow",
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "refresh_alarms_lambda_policy" {
  name   = "refresh-alarms-lambda-policy"
  role   = aws_iam_role.refresh_alarms_lambda_role.id
  policy = file("${path.module}/Lambda/refresh_alarms_lambda/lambda_policy.json")
}

# --- Create Lambda Functions ---

data "archive_file" "create_alarms_lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/Lambda/create_alarms_lambda"
  output_path = "${path.module}/Lambda/create_alarms_lambda.zip"
}

resource "aws_lambda_function" "create_alarms_lambda" {
  filename         = data.archive_file.create_alarms_lambda_zip.output_path
  function_name    = "opensearch-create-alarms"
  role             = aws_iam_role.create_alarms_lambda_role.arn
  handler          = "main.lambda_handler"
  source_code_hash = data.archive_file.create_alarms_lambda_zip.output_base64sha256
  runtime          = var.create_alarms_lambda.runtime # Or a newer compatible Python version
  timeout          = 300 # 5 minutes
  memory_size      = 128
  # kms_key_arn = var.kms_key_id

  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.create_alarms_lambda.name
  }

  environment {
    variables = {
      ALARM_ACTIONS = var.create_alarms_lambda.ALARM_ACTIONS
      # Example mapping, replace with your actual account IDs and names
      ACCOUNT_ID_TO_NAME_MAPPING = jsonencode(var.create_alarms_lambda.ACCOUNT_ID_TO_NAME_MAPPING)
      ALARM_CONFIGS = jsonencode({
        ThroughputThrottle = var.ThroughputThrottle
        IopsThrottle = var.IopsThrottle
        MasterCPUUtilization = var.MasterCPUUtilization
        CPUUtilization = var.CPUUtilization
        ClusterStatusRed = var.ClusterStatusRed
        ClusterStatusYellow = var.ClusterStatusYellow
        FreeStorageSpace = var.FreeStorageSpace
        ThreadpoolWriteQueue = var.ThreadpoolWriteQueue
        ThreadpoolSearchQueue = var.ThreadpoolSearchQueue
        JVMMemoryPressure = var.JVMMemoryPressure
        MasterOldGenJVMMemoryPressure = var.MasterOldGenJVMMemoryPressure
        OldGenJVMMemoryPressure = var.OldGenJVMMemoryPressure
        ThreadpoolSearchRejected = var.ThreadpoolSearchRejected
        ThreadpoolWriteRejected = var.ThreadpoolWriteRejected
        MinimumFreeStorageSpace = var.MinimumFreeStorageSpace
        ReadLatency = var.ReadLatency
        WriteLatency = var.WriteLatency
      })
      NOTIFICATION_WEBHOOK_URL = var.NOTIFICATION["WEBHOOK_URL"]
      NOTIFICATION_PLATFORM    = var.NOTIFICATION["PLATFORM"]
      LOG_LEVEL = var.create_alarms_lambda.LOG_LEVEL
    }
  }
}

data "archive_file" "delete_alarms_lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/Lambda/delete_alarms_lambda"
  output_path = "${path.module}/Lambda/delete_alarms_lambda.zip"
}

resource "aws_lambda_function" "delete_alarms_lambda" {
  filename         = data.archive_file.delete_alarms_lambda_zip.output_path
  function_name    = "opensearch-delete-alarms"
  role             = aws_iam_role.delete_alarms_lambda_role.arn
  handler          = "main.lambda_handler"
  source_code_hash = data.archive_file.delete_alarms_lambda_zip.output_base64sha256
  runtime          = var.delete_alarms_lambda.runtime # Or a newer compatible Python version
  timeout          = 300 # 5 minutes
  memory_size      = 128
  # kms_key_arn = var.kms_key_id

  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.delete_alarms_lambda.name
  }

  environment {
    variables = {
      # Example mapping, replace with your actual account IDs and names
      ACCOUNT_ID_TO_NAME_MAPPING = jsonencode(var.delete_alarms_lambda.ACCOUNT_ID_TO_NAME_MAPPING)
      LOG_LEVEL = var.delete_alarms_lambda.LOG_LEVEL
      NOTIFICATION_WEBHOOK_URL = var.NOTIFICATION["WEBHOOK_URL"]
      NOTIFICATION_PLATFORM    = var.NOTIFICATION["PLATFORM"]
      TEAMS_WEBHOOK_URL = "https://prod-183.westeurope.logic.azure.com:443/workflows/0ba9611a5da74035868e2164f49861fa/triggers/manual/paths/invoke?api-version=2016-06-01&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=CBhAjqqdu80nFKlbGxNtgNbnOaayZO5XS9szuC-I1kM"
    }
  }
}

data "archive_file" "refresh_alarms_lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/Lambda/refresh_alarms_lambda"
  output_path = "${path.module}/Lambda/refresh_alarms_lambda.zip"
}

resource "aws_lambda_function" "refresh_alarms_lambda" {
  filename         = data.archive_file.refresh_alarms_lambda_zip.output_path
  function_name    = "opensearch-refresh-alarms"
  role             = aws_iam_role.refresh_alarms_lambda_role.arn
  handler          = "main.lambda_handler"
  source_code_hash = data.archive_file.refresh_alarms_lambda_zip.output_base64sha256
  runtime          = var.refresh_alarms_lambda.runtime # Or a newer compatible Python version
  timeout          = 300 # 5 minutes
  memory_size      = 128
  # kms_key_arn = var.kms_key_id

  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.refresh_alarms_lambda.name
  }

  environment {
    variables = {
      CREATE_ALARMS_LAMBDA_ARN = aws_lambda_function.create_alarms_lambda.arn
      LOG_LEVEL = var.refresh_alarms_lambda.LOG_LEVEL
      CREATE_ALARMS_FUNCTION_NAME = aws_lambda_function.create_alarms_lambda.function_name
    }
  }
}
