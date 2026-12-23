variable "function_name" {
  description = "Name of the Lambda function. Also used to name its role and log group."
  type        = string
}

variable "source_dir" {
  description = "Directory containing the Lambda source code."
  type        = string
}

variable "handler" {
  description = "Lambda handler."
  type        = string
}

variable "runtime" {
  description = "Lambda runtime."
  type        = string
  default     = "python3.12"
}

variable "timeout" {
  description = "Lambda timeout in seconds."
  type        = number
  default     = 300
}

variable "memory_size" {
  description = "Lambda memory in MB."
  type        = number
  default     = 256
}

variable "environment_variables" {
  description = "Environment variables for the function."
  type        = map(string)
  default     = {}
}

variable "kms_key_arn" {
  description = "KMS key ARN for environment variables and logs. Null uses AWS-managed encryption."
  type        = string
  default     = null
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention in days."
  type        = number
  default     = 7
}

variable "subnet_ids" {
  description = "Subnets to run the function in. Leave empty to run outside a VPC."
  type        = list(string)
  default     = []
}

variable "security_group_ids" {
  description = "Security groups for the function. Required when subnet_ids is set."
  type        = list(string)
  default     = []
}

variable "dead_letter_target_arn" {
  description = "SQS queue or SNS topic ARN for failed async invocations. Null disables it. The caller must grant the role permission to write to it."
  type        = string
  default     = null
}

variable "tags" {
  description = "Tags to apply to all resources."
  type        = map(string)
  default     = {}
}
