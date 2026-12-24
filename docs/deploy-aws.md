# Deploying to AWS

One deployment watches every region you list, in one AWS account.

> Tested against an emulated AWS only. Start in an account where a surprise is acceptable, with `dry_run: true`.

## First look, without changing anything

[`examples/first-run`](../examples/first-run) covers all five services with `dry_run` on and no chat channels, so it needs no
secrets. It creates AutoAlarms itself (a function, queues, a bucket, roles and event rules) but **no alarms**.

1. Set your region in both `examples/first-run/main.tf` and `examples/first-run/config/autoalarms.yaml`.
2. Build and deploy, from the root of this repository, inside a virtualenv:

   ```bash
   make setup && make package
   cd examples/first-run && terraform init && terraform apply
   ```

3. Wait about ten minutes, then see what it would do. Use the region from step 1:

   ```bash
   cd ../.. && aws logs tail /aws/lambda/autoalarms --region eu-west-1 --since 1h --format short | python scripts/summary.py
   ```

   The summary leaves out account numbers and resource names, so it can go into an issue. Read it before you share it.
4. To stop here, run `terraform destroy` in `examples/first-run`. There are no alarms to clean up.

The rest of this page is the full setup.

## What you need

- Terraform 1.5 or newer, with the AWS provider 6.0 or newer
- CloudTrail switched on in each region, for MSK, ElastiCache, OpenSearch and auto scaling group events and as a second source for RDS tag changes
- Permission to create Lambda functions, queues, buckets, IAM roles and EventBridge rules
- Until the first release: Python 3.12 or newer and this repository, to build the function package

## 1. Store your channel secrets

In the region where AutoAlarms will run:

```bash
aws ssm put-parameter --type SecureString --name /autoalarms/slack --value 'https://hooks.slack.com/...'
```

## 2. Write the config

Copy [`examples/aws/config`](../examples/aws/config) and edit it. All settings are in [config.md](references/config.md).
For a first run, add this to `autoalarms.yaml`:

```yaml
safety: { dry_run: true }
```

## 3. Deploy

```bash
make setup     # inside a virtualenv
make package   # builds the function into the module folder
```

```hcl
provider "aws" {
  region = "eu-west-1" # where AutoAlarms runs
}

module "autoalarms" {
  source     = "/path/to/autoalarms/deploy/aws/terraform"
  config_dir = "${path.module}/config"
}
```

```bash
terraform init && terraform apply
```

Creating the queues takes a minute or two. Uploading the config starts the first run.

## 4. Check it

The log group `/aws/lambda/autoalarms` has one JSON line per run, listing what was created, or in a dry run, what
would be. When you are happy, remove `dry_run` and apply again.

- **Nothing in the log**: look in the `autoalarms-dead-letters` queue.
- **"the configuration was refused"**: the log names the file and field. Fix it and apply again.
- **No chat message**: look for `channel` in the log. A wrong webhook is reported there.

## Options

| Variable | Default | Purpose |
| --- | --- | --- |
| `config_dir` | required | Folder with your config files |
| `name` | `autoalarms` | Name for everything the module creates |
| `log_level`, `log_retention_days` | `INFO`, `30` | Logging |
| `failure_actions` | none | SNS topics to notify when AutoAlarms itself keeps failing |
| `secrets_kms_key_arns` | none | Your own KMS keys, if they encrypt the secrets |
| `tags` | none | Tags for everything the module creates |

## What it may do in your account

It can read RDS databases, MSK clusters, ElastiCache caches, OpenSearch domains, EC2 instances, auto scaling groups, instance types, alarms and tags. It can only create, change or delete alarms whose name
starts with your `alarm_prefix`; the IAM policy enforces that. It can read only the secrets your config names.

## Removing it

`terraform destroy` removes AutoAlarms but **not the alarms it made**. To remove those first, set
`obsolete_alarms: delete` in `autoalarms.yaml` and `enabled: false` in every service file, raise `max_deletions_per_run` if needed, apply, and wait for
the run to finish.
