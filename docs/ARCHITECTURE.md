# Automated Event-Driven CloudWatch Dashboard for Amazon OpenSearch Service

## Problem Statement

CloudWatch Metrics Explorer lacks native "Automatic Dashboards" for OpenSearch Service (unlike EC2 or Lambda). This leads to high operational maintenance as domains are added or removed.

Additionally, the standard `FreeStorageSpace` metric is a raw value (bytes/GiB). In a multi-domain dashboard, this is misleading: 10 GB free on a 20 GB domain is healthy, but 10 GB free on a 1 TB domain is critical.

**Solution:** An event-driven Lambda that dynamically rebuilds a CloudWatch Dashboard using Metric Math to display storage as a percentage.

---

## 1. Architecture: Event Flow

```
┌─────────────────────────────────────────────────────────────────┐
│  OpenSearch API Operations                                      │
│  (CreateDomain, DeleteDomain, UpdateDomainConfig)               │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   │ CloudTrail logs API call
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│  EventBridge Rule                                               │
│  Pattern: aws.es API calls via CloudTrail                       │
│  Events: CreateDomain, DeleteDomain, UpdateDomainConfig         │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   │ Trigger
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│  Lambda Function (Python 3.12+)                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ 1. List all OpenSearch domains (list_domain_names)        │  │
│  │ 2. Describe each domain (describe_domain_config)          │  │
│  │ 3. Calculate TotalStorage = VolumeSize x InstanceCount    │  │
│  │ 4. Generate dashboard JSON with Metric Math widgets       │  │
│  │ 5. Call PutDashboard API                                  │  │
│  └───────────────────────────────────────────────────────────┘  │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   │ PutDashboard
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│  CloudWatch Dashboard                                           │
│  - Storage % widgets with Metric Math                           │
│  - CPU, JVM, search latency metrics                             │
│  - Auto-updated whenever domains change                         │
└─────────────────────────────────────────────────────────────────┘
```

**Flow Details:**

1. **Event Source:** CloudTrail must be enabled (usually is in production accounts).
2. **EventBridge Rule:** Filters for OpenSearch domain lifecycle events.
3. **Lambda Invocation:** Executes synchronously (simple retry on failure via EventBridge).
4. **Full Refresh Logic:** Lambda doesn't parse the event -- it rebuilds the entire dashboard from scratch.
5. **Dashboard Update:** Atomic replacement via `put_dashboard()`.

---

## 2. Full Refresh vs. Incremental Update

### Recommendation: Full Refresh (Strongly Preferred)

| Dimension | Full Refresh | Incremental |
|-----------|--------------|-------------|
| **Correctness** | Always reflects current state | Can drift if events missed |
| **Simplicity** | ~50 LOC Lambda | 200+ LOC with state management |
| **Idempotency** | Every run produces same result | Must track previous state |
| **Error Recovery** | Self-healing (next run fixes it) | Corrupted state requires manual fix |
| **Performance** | ~2-3s for 20 domains | ~500ms per event |

**The Trade-off:**

Full Refresh calls `list_domain_names()` and `describe_domain()` for every event. With 19 domains:

- API calls: 1 (list) + 19 (describe) = 20 calls
- Lambda runtime: ~2-3 seconds
- Cost: Negligible (~$0.0001 per invocation)

**When Incremental makes sense:** 500+ domains where the describe loop becomes expensive (30+ seconds). At 19 domains, Full Refresh is the pragmatic choice.

---

## 3. Storage Percentage: Metric Math Implementation

### The Challenge

OpenSearch publishes `FreeStorageSpace` (bytes available) but does **not** publish `TotalStorageSpace` or `UsedStorageSpace`.

### The Solution

The Lambda calculates total storage from domain configuration and injects it as a constant into the Metric Math expression:

```python
# In Lambda
volume_size_gb = domain_config['EBSOptions']['VolumeSize']
instance_count = domain_config['ElasticsearchClusterConfig']['InstanceCount']
total_bytes = volume_size_gb * instance_count * 1024**3  # Convert GB to bytes

# In dashboard JSON generation
expression = f"100 - (m1 / {total_bytes} * 100)"
```

### Dashboard Widget JSON

```json
{
  "type": "metric",
  "x": 0,
  "y": 10,
  "width": 12,
  "height": 6,
  "properties": {
    "title": "Storage Used % (Domain: bankpartners)",
    "region": "eu-west-1",
    "period": 300,
    "stat": "Average",
    "view": "timeSeries",
    "metrics": [
      [
        {
          "expression": "100 - (m1 / 322122547200 * 100)",
          "label": "Storage Used %",
          "id": "e1"
        }
      ],
      [
        "AWS/ES",
        "FreeStorageSpace",
        "DomainName",
        "bankpartners",
        "ClientId",
        "482004427340",
        { "id": "m1", "visible": false }
      ]
    ],
    "annotations": {
      "horizontal": [
        { "value": 80, "label": "80% threshold", "color": "#ff7f0e" },
        { "value": 90, "label": "90% critical", "color": "#d62728" }
      ]
    },
    "yAxis": {
      "left": { "min": 0, "max": 100 }
    }
  }
}
```

The `total_bytes` value (e.g., `322122547200`) is baked into the expression at generation time. This is acceptable because `UpdateDomainConfig` events trigger a dashboard rebuild, so resized volumes are picked up automatically.

---

## 4. EventBridge Pattern

```json
{
  "source": ["aws.es"],
  "detail-type": ["AWS API Call via CloudTrail"],
  "detail": {
    "eventSource": ["es.amazonaws.com"],
    "eventName": ["CreateDomain", "DeleteDomain", "UpdateDomainConfig"]
  }
}
```

**Prerequisite:** CloudTrail must be enabled and logging management events for OpenSearch.

---

## 5. IAM Policy (Least Privilege)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DiscoverOpenSearchDomains",
      "Effect": "Allow",
      "Action": [
        "es:ListDomainNames",
        "es:DescribeDomain",
        "es:DescribeDomainConfig"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ManageDashboard",
      "Effect": "Allow",
      "Action": [
        "cloudwatch:PutDashboard"
      ],
      "Resource": "arn:aws:cloudwatch:eu-west-1:482004427340:dashboard/OpenSearch-AutoDashboard"
    },
    {
      "Sid": "CloudWatchLogsForLambda",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:eu-west-1:482004427340:log-group:/aws/lambda/opensearch-dashboard-updater:*"
    }
  ]
}
```

**Why these permissions:**

- `es:ListDomainNames` -- Discover all domains (no resource-level support, requires `*`)
- `es:DescribeDomain` -- Get endpoint and status
- `es:DescribeDomainConfig` -- Required for `VolumeSize` and `InstanceCount` (storage calculation)
- `cloudwatch:PutDashboard` -- Update specific dashboard (scoped to resource ARN)
- `logs:*` -- Standard Lambda logging (scoped to function log group)

**Not included (not needed):**

- `cloudwatch:GetDashboard` -- Full Refresh doesn't read existing dashboard
- `es:UpdateDomain*` -- Read-only operation
- `sts:AssumeRole` -- Unless cross-account

---

## 6. CloudWatch Metrics Insights vs. Custom Lambda

| Feature | Metrics Insights | Custom Lambda + Metric Math |
|---------|------------------|------------------------------|
| **Dynamic domain discovery** | Yes (SQL `FROM SCHEMA()`) | Yes (API-driven) |
| **Storage % calculation** | **No** | **Yes** |
| **Widget flexibility** | Limited to line/bar charts | Full dashboard customization |
| **Maintenance** | Zero-code after setup | Requires Lambda deployment |
| **Real-time updates** | Query-time | Event-driven |
| **Cost** | $0.01 per 1000 metrics scanned | $0.20 per 1M Lambda requests |

### Why Metrics Insights Cannot Replace This

```sql
SELECT AVG(FreeStorageSpace)
FROM SCHEMA("AWS/ES", DomainName)
WHERE DomainName LIKE '%'
```

This gives `FreeStorageSpace` in bytes, but cannot calculate the percentage because:

1. `TotalStorage` is not a published CloudWatch metric.
2. Metrics Insights cannot call the `DescribeDomainConfig` API.
3. You would need to hardcode domain names and storage sizes in the query (defeats the purpose).

**Verdict:** The custom Lambda approach is required for storage percentage calculations. Metrics Insights would only work if OpenSearch published a native `StorageUsedPercent` metric.

---

## 7. Key Gotchas

### CloudTrail Delay

CloudTrail events can have 5-15 minute delays. The dashboard won't update instantly after domain creation. **Mitigation:** Add a scheduled EventBridge rule (runs hourly) to ensure convergence.

### API Throttling

`describe_domain_config()` has a rate limit (~10 TPS burst). With 50+ domains, Lambda might get throttled. **Mitigation:** boto3 retries handle this automatically. Not a concern at 19 domains.

### Dashboard Size Limit

CloudWatch dashboards are limited to ~100KB JSON. **Mitigation:** At 19 domains this is well within limits. At 100+ domains, create multiple dashboards or use widget grouping.

### Baked Metric Math Constants

The `total_bytes` value is baked into the dashboard JSON. If you resize a domain's EBS volumes, the percentage will be wrong until the next Lambda run. **Mitigation:** `UpdateDomainConfig` is included in the EventBridge pattern, so a resize triggers recalculation.

### Multi-AZ Domain Complexity

For Multi-AZ deployments, `InstanceCount` includes replicas. Storage calculation is correct (total across all instances). No mitigation needed.

---

## 8. Implementation Plan

### Phase I: Skeleton

**Goal:** Prove the end-to-end flow with a single widget for one domain.

1. Create `lambda/dashboard_updater.py` with handler that targets a single domain
2. Hardcode dashboard name: `OpenSearch-AutoDashboard-Dev`
3. Deploy Lambda manually with IAM role from Section 5
4. Validate storage percentage in CloudWatch console

**Success Criteria:** One widget, one domain, correct storage percentage, dashboard visible in console.

### Phase II: Production Hardening

**Goal:** Full Refresh for all domains with EventBridge integration.

1. Extend Lambda to loop through all domains from `list_domain_names()`
2. Build widgets for each domain (storage %, CPU, JVM, search latency)
3. Add layout logic (12-column grid, auto-position calculation)
4. Deploy EventBridge rule
5. Test end-to-end with a domain config change
6. Handle errors: skip domains that fail `describe_domain_config()` (log warning, continue)

**Success Criteria:** Dashboard auto-updates when any domain changes, all domains visible, error handling tested.

### Phase III: Observability

**Goal:** Monitor the monitor.

1. CloudWatch Alarm: Lambda errors > 0 in 5 minutes
2. CloudWatch Alarm: Lambda duration > 10 seconds
3. Add scheduled hourly EventBridge rule (convergence safety net)
4. Log widget count vs. domain count discrepancies
5. Cross-region support (if needed)

---

## 9. File Structure

```
AutoAlarms/
├── README.md
├── CLAUDE.md                            # Project preferences
├── es-dashboard.json                    # Existing manual dashboard (reference)
├── docs/
│   └── ARCHITECTURE.md                  # This document
└── AWS/Opensearch/MetricDashboards/
    ├── infrastructure/                  # All IaC (Terraform + policy files)
    │   ├── providers.tf
    │   ├── variables.tf
    │   ├── iam.tf
    │   ├── lambda.tf
    │   ├── eventbridge.tf
    │   ├── alarms.tf
    │   ├── outputs.tf
    │   ├── lambda_role_policy.json      # IAM policy (loaded by iam.tf)
    │   └── eventbridge_rule.json        # EventBridge pattern (reference)
    ├── src/                             # Lambda source (small modules)
    │   ├── config.py                    # Env vars, constants, AWS clients
    │   ├── handler.py                   # Lambda entry point
    │   ├── domains.py                   # Domain discovery + config
    │   ├── widgets.py                   # Widget builders
    │   ├── dashboard.py                 # Dashboard assembly + put
    │   └── requirements.txt
    └── tests/
        ├── unit/                        # Fast, no AWS calls (pytest + moto)
        ├── integration/                 # LocalStack-backed
        └── test_event.json              # Sample EventBridge event
```

---

## 10. What Not to Build

- **Incremental update logic** -- not needed at 19 domains
- **Cross-region support** -- until required
- **DynamoDB caching** -- premature optimization
- **Shell deploy scripts** -- Terraform handles deployment
