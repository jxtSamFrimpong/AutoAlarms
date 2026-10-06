variable "ThroughputThrottle" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 300)
    statistic = optional(string, "Sum")
    threshold = optional(number, 1)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "IopsThrottle" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 300)
    statistic = optional(string, "Sum")
    threshold = optional(number, 1)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "MasterCPUUtilization" {
  type = object({
    datapoints_to_alarm = optional(number, 3)
    evaluation_periods = optional(number, 3)
    period = optional(number, 900)
    statistic = optional(string, "Maximum")
    threshold = optional(number, 50)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "CPUUtilization" {
  type = object({
    datapoints_to_alarm = optional(number, 3)
    evaluation_periods = optional(number, 3)
    period = optional(number, 900)
    statistic = optional(string, "Maximum")
    threshold = optional(number, 80)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "FreeStorageSpace" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 60)
    statistic = optional(string, "Minimum")
    threshold = optional(number, 0.25)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "ClusterStatusRed" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 60)
    statistic = optional(string, "Maximum")
    threshold = optional(number, 1)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "ClusterStatusYellow" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 60)
    statistic = optional(string, "Maximum")
    threshold = optional(number, 1)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "JVMMemoryPressure" {
  type = object({
    datapoints_to_alarm = optional(number, 3)
    evaluation_periods = optional(number, 5)
    period = optional(number, 60)
    statistic = optional(string, "Maximum")
    threshold = optional(number, 95)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }

}

variable "OldGenJVMMemoryPressure" {
  type = object({
    datapoints_to_alarm = optional(number, 3)
    evaluation_periods = optional(number, 5)
    period = optional(number, 60)
    statistic = optional(string, "Maximum")
    threshold = optional(number, 80)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }

}

variable "MasterOldGenJVMMemoryPressure" {
  type = object({
    datapoints_to_alarm = optional(number, 3)
    evaluation_periods = optional(number, 5)
    period = optional(number, 60)
    statistic = optional(string, "Maximum")
    threshold = optional(number, 80)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "ThreadpoolSearchRejected" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods  = optional(number, 12)
    period              = optional(number, 300)
    treat_missing_data  = optional(string, "notBreaching")
    statistic           = optional(string, "Maximum")
    threshold           = optional(number, 0)
  })
  default = {}
}

variable "ThreadpoolWriteRejected" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods  = optional(number, 12)
    period              = optional(number, 300)
    treat_missing_data  = optional(string, "notBreaching")
    statistic           = optional(string, "Maximum")
    threshold           = optional(number, 0)
  })
  default = {}
}


variable "MinimumFreeStorageSpace" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 300)
    statistic = optional(string, "Minimum")
    threshold = optional(number, 1)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }

}


variable "ThreadpoolWriteQueue" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 60)
    statistic = optional(string, "Average")
    threshold = optional(number, 100)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
  
}

variable "ThreadpoolSearchQueue" {
  type = object({
    datapoints_to_alarm = optional(number, 1)
    evaluation_periods = optional(number, 1)
    period = optional(number, 60)
    statistic = optional(string, "Average")
    threshold = optional(number, 100)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "WriteLatency" {
  type = object({
    datapoints_to_alarm = optional(number, 3)
    evaluation_periods = optional(number, 5)
    period = optional(number, 60)
    statistic = optional(string, "Average")
    threshold = optional(number, 1)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}

variable "ReadLatency" {
  type = object({
    datapoints_to_alarm = optional(number, 3)
    evaluation_periods = optional(number, 5)
    period = optional(number, 60)
    statistic = optional(string, "Average")
    threshold = optional(number, 1)
    treat_missing_data = optional(string, "missing")
  })
  default = {
    
  }
}