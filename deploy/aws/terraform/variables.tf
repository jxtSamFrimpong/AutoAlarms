variable "config_dir" {
  description = "Folder with autoalarms.yaml and one YAML file per service."
  type        = string

  validation {
    condition     = fileexists("${var.config_dir}/autoalarms.yaml")
    error_message = "config_dir must contain autoalarms.yaml."
  }
}

variable "name" {
  description = "Name for the resources this module creates."
  type        = string
  default     = "autoalarms"
}

variable "package" {
  description = "Path to the function package. Releases of this module include it."
  type        = string
  default     = null
}

variable "log_level" {
  description = "DEBUG, INFO, WARNING or ERROR."
  type        = string
  default     = "INFO"
}

variable "log_retention_days" {
  description = "How long to keep the function's logs."
  type        = number
  default     = 30
}

variable "secrets_kms_key_arns" {
  description = "Customer-managed KMS keys that encrypt your channel secrets, if any."
  type        = list(string)
  default     = []
}

variable "failure_actions" {
  description = "ARNs to notify, such as SNS topics, when AutoAlarms itself keeps failing."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Tags for the resources this module creates."
  type        = map(string)
  default     = {}
}
