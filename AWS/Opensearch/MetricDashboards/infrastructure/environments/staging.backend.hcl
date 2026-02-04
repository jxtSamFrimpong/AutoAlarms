bucket         = "autoalarms-terraform-state-staging"
key            = "opensearch-dashboards/terraform.tfstate"
region         = "eu-west-1"
dynamodb_table = "autoalarms-terraform-lock-staging"
encrypt        = true
