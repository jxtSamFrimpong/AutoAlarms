# EC2 Monitoring Configuration

## What every instance gets

All running EC2 instances automatically receive the **CloudWatch agent** regardless of any tag configuration.

Two optional exclusion filters control the rest:

| Filter | What it blocks |
|---|---|
| `DATADOG_EXCLUSION_TAGS` | Datadog agent installation |
| `ALARM_EXCLUSION_TAGS` | CloudWatch alarm creation |

---

## Tag filter format

Both filters accept a JSON object mapping tag keys to a list of values:

```json
{"TagKey": ["value1", "value2"]}
```

Use `["*"]` to match **any instance that has the tag key**, regardless of its value:

```json
{"TagKey": ["*"]}
```

- Value matching is **case-insensitive** (`"DEV"` matches `"dev"`)
- Multiple keys in the same filter act as **OR** — any single match triggers the exclusion
- Filters are **independent** — a match in one does not affect the other

---

## Terraform variables

```hcl
# Exclude instances from Datadog installation
datadog_exclusion_tags = jsonencode({
  "eks:cluster-name"          = ["*"]               # all EKS nodes
  "aws:autoscaling:groupName" = ["*"]               # all ASG instances
  "Environment"               = ["dev", "test", "sandbox"]
})

# Exclude instances from CloudWatch alarm creation
alarm_exclusion_tags = jsonencode({
  "aws:autoscaling:groupName" = ["*"]               # avoid per-instance alarm sprawl in ASGs
})
```

---

## Common scenarios

### EKS nodes — no Datadog, no alarms

EKS workloads are observed through Kubernetes-native tooling; individual instance alarms add noise.

```hcl
datadog_exclusion_tags = jsonencode({ "eks:cluster-name" = ["*"] })
alarm_exclusion_tags   = jsonencode({ "eks:cluster-name" = ["*"] })
```

### ASG instances — keep Datadog, skip per-instance alarms

ASG instances are ephemeral; alarm at the ASG or target group level instead.

```hcl
alarm_exclusion_tags = jsonencode({ "aws:autoscaling:groupName" = ["*"] })
```

### Dev/test — no Datadog (cost saving), keep alarms

```hcl
datadog_exclusion_tags = jsonencode({ "Environment" = ["dev", "test", "sandbox"] })
```

### Specific EKS cluster only

```hcl
datadog_exclusion_tags = jsonencode({ "eks:cluster-name" = ["example-cluster"] })
alarm_exclusion_tags   = jsonencode({ "eks:cluster-name" = ["example-cluster"] })
```

---

## Decision matrix

| Instance has exclusion tag | install_cloudwatch | install_datadog | create_alarms |
|---|---|---|---|
| Neither filter matches | ✅ | ✅ | ✅ |
| Matches `DATADOG_EXCLUSION_TAGS` only | ✅ | ❌ | ✅ |
| Matches `ALARM_EXCLUSION_TAGS` only | ✅ | ✅ | ❌ |
| Matches both filters | ✅ | ❌ | ❌ |

---

## Troubleshooting

Check the Lambda CloudWatch logs and search for the instance ID:

```
# CloudWatch Logs Insights
fields @timestamp, @message
| filter @message like /i-<instance-id>/
| sort @timestamp desc
| limit 50
```

The checker logs one of these for each filter:

```
Instance i-xxxx: Datadog excluded — matched tag eks:cluster-name=prod-cluster
Instance i-xxxx: Datadog will be installed
Instance i-xxxx: CloudWatch alarms excluded — matched tag aws:autoscaling:groupName=web-asg
Instance i-xxxx: CloudWatch alarms will be created
```
