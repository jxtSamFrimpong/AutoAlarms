# terraform {
#   required_providers {
#     aws = {
#       source  = "hashicorp/aws"
#       version = "~> 6.0"
#     }
#   }

#     backend "s3" {
#       bucket = "hubtelterraformdev"
#       key    = "IaC/Common/Cloudwatch/AutoAlarms/EC2/CW-Agent/terraform.tfstate"
#       region = "eu-west-1"
#     }
# }

# provider "aws" {
#     region = var.aws_region
#   default_tags {
#     tags = var.default_tags
#   }
# }