variable "CPUUtilization" {
  type = object({
    threshold           = optional(number, 60)
    period              = optional(number, 300)
    evaluation_periods  = optional(number, 1)
    statistic           = optional(string, "Average")
    treat_missing_data  = optional(string, "breaching")
    datapoints_to_alarm = optional(number, 1)
  })
  default = {}
}

variable "KafkaDataLogsDiskUsed" {
  type = object({
    threshold           = optional(number,60)
    period              = optional(number, 300)
    evaluation_periods  = optional(number, 1)
    statistic           = optional(string, "Average")
    treat_missing_data  = optional(string, "missing")
    datapoints_to_alarm = optional(number, 1)
  })
  default = {}
}

variable "HeapMemoryAfterGC" {
  type = object({
    threshold           = optional(number, 60)
    period              = optional(number, 300)
    evaluation_periods  = optional(number, 1)
    statistic           = optional(string, "Average")
    treat_missing_data  = optional(string, "missing")
    datapoints_to_alarm = optional(number, 1)
  })
  default = {}
}