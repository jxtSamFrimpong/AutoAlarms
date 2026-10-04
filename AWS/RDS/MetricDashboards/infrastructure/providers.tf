terraform {
  required_version = ">= 1.11"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}

provider "aws" {
  region  = var.region
  profile = "paula"

  default_tags {
    tags = {
      Application      = "RDS-Dashboard-Automation"
      ManagedBy        = "AutoAlarms"
      Environment      = var.environment
      AutoAlarmVersion = var.autoalarms_version
    }
  }
}
