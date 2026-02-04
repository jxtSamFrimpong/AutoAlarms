terraform {
  required_version = ">= 1.6"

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
  region = var.region

  default_tags {
    tags = {
      Application      = "OpenSearch-Dashboard-Automation"
      ManagedBy        = "AutoAlarms"
      Environment      = try(terraform.workspace, var.Environment)
      AutoAlarmVersion = var.AutoAlarms.Version
    }
  }
}
