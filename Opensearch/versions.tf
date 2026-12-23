terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.76.0"
    }
  }

    # backend "s3" {
    #   bucket = "hubtelterraform"
    #   key    = "IaC/Common/Cloudwatch/AutoAlarms/Opensearch/terraform.tfstate"
    #   region = "eu-west-1"
    # }
}

provider "aws" {
    region = var.region
  default_tags {
    tags = var.default_tags
  }
}