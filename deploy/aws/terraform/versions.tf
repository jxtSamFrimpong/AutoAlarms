terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source = "hashicorp/aws"
      # 6.0 lets one provider manage resources in many regions.
      version = ">= 6.0"
    }
  }
}
