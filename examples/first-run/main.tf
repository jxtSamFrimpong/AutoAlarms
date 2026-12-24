provider "aws" {
  region = "eu-west-1" # Where AutoAlarms runs. The regions it watches are in config/autoalarms.yaml.
}

module "autoalarms" {
  source = "../../deploy/aws/terraform"

  config_dir = "${path.module}/config"
}
