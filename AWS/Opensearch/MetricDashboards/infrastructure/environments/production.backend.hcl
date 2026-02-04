bucket         = "autoalarms-terraform-state-production"
key            = "opensearch-dashboards/terraform.tfstate"
region         = "eu-west-1"
dynamodb_table = "autoalarms-terraform-lock-production"
encrypt        = true
