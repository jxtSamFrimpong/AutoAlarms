# OpenSearch Alarm Catalogue

> **Status**: Built 2026-12-23. AWS facts were read the same day.

Sources: [recommended alarms](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/cloudwatch-alarms.html) ·
[metrics](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/managedomains-cloudwatchmetrics.html)

| Alarm | Metric | Fires at | Period | Applies to | Source |
| --- | --- | --- | --- | --- | --- |
| `status_red` | `ClusterStatus.red` | >= 1 | 1 min x 1 | Every domain | AWS |
| `status_yellow` | `ClusterStatus.yellow` | >= 1 | 1 min x 5 | Every domain | AWS |
| `writes_blocked` | `ClusterIndexWritesBlocked` | >= 1 | 5 min x 1 | Every domain | AWS |
| `nodes` | `Nodes` | fewer than expected | 5 min x 3 | Every domain | Ours |
| `snapshot_failed` | `AutomatedSnapshotFailure` | >= 1 | 1 min x 1 | Every domain | AWS |
| `storage_free` | `FreeStorageSpace` | <= 25% of a node's disk | 1 min x 1 | Every domain | AWS |
| `throughput_throttled` | `ThroughputThrottle` | >= 1 | 5 min x 1 | EBS disks | Ours |
| `iops_throttled` | `IopsThrottle` | >= 1 | 5 min x 1 | EBS disks | Ours |
| `read_latency` | `ReadLatency` | >= 1 second | 1 min x 3 | EBS disks | Ours |
| `write_latency` | `WriteLatency` | >= 1 second | 1 min x 3 | EBS disks | Ours |
| `cpu` | `CPUUtilization` | >= 80 | 15 min x 3 | Every domain | AWS |
| `jvm_memory` | `JVMMemoryPressure` | >= 95 | 1 min x 3 | Every domain | AWS |
| `old_gen_memory` | `OldGenJVMMemoryPressure` | >= 80 | 1 min x 3 | Every domain | AWS |
| `shards` | `shards.active` | >= AWS's recommended maximum | 1 min x 1 | Every domain | AWS |
| `server_errors` | `5xx` | >= 10% of requests | 1 min x 5 | Every domain | AWS |
| `write_queue` | `ThreadpoolWriteQueue` | >= 100 | 1 min x 1 | Every domain | AWS |
| `search_queue` | `ThreadpoolSearchQueue` | >= 500 | 1 min x 1 | Every domain | AWS |
| `search_queue_peak` | `ThreadpoolSearchQueue` | >= 5,000 | 1 min x 1 | Every domain | AWS |
| `writes_rejected` | `ThreadpoolWriteRejected` | >= 1 | 1 min x 1 | Every domain | AWS |
| `searches_rejected` | `ThreadpoolSearchRejected` | >= 1 | 1 min x 1 | Every domain | AWS |
| `master_cpu` | `MasterCPUUtilization` | >= 50 | 15 min x 3 | Dedicated masters | AWS |
| `master_jvm_memory` | `MasterJVMMemoryPressure` | >= 95 | 1 min x 3 | Dedicated masters | AWS |
| `master_old_gen_memory` | `MasterOldGenJVMMemoryPressure` | >= 80 | 1 min x 3 | Dedicated masters | AWS |
| `master_unreachable` | `MasterReachableFromNode` | < 1 | 5 min x 1 | Every domain | AWS |
| `key_disabled` | `KMSKeyError` | >= 1 | 1 min x 1 | Encryption at rest | AWS |
| `key_lost` | `KMSKeyInaccessible` | >= 1 | 1 min x 1 | Encryption at rest | AWS |
| `warm_cpu` | `WarmCPUUtilization` | >= 80 | 15 min x 3 | Warm nodes | AWS |
| `warm_jvm_memory` | `WarmJVMMemoryPressure` | >= 95 | 1 min x 3 | Warm nodes | AWS |
| `warm_old_gen_memory` | `WarmOldGenJVMMemoryPressure` | >= 80 | 1 min x 3 | Warm nodes | AWS |
| `warm_queue` | `HotToWarmMigrationQueueSize` | >= 20 | 1 min x 3 | Warm nodes | AWS |
| `warm_failed` | `HotToWarmMigrationFailureCount` | >= 1 | 1 min x 1 | Warm nodes | AWS |
| `cold_queue` | `WarmToColdMigrationQueueSize` | >= 20 | 1 min x 3 | Cold storage | AWS |
| `cold_failed` | `WarmToColdMigrationFailureCount` | >= 1 | 1 min x 1 | Cold storage | AWS |

## Where we differ from AWS

- **`nodes`**: AWS suggests a one-day period. After you add nodes, that would fire for a whole day, because the domain did
  have fewer nodes that day. Ours needs 15 minutes with a node missing.
- **Throttling and disk latency** are not on AWS's list. They come from the original tool.
- **`server_errors`**: AWS gives 10% but no duration. Ours needs 5 minutes.

## Lesson: rejected requests only count up

`ThreadpoolWriteRejected` and `ThreadpoolSearchRejected` never go down until a node restarts. An alarm on the value itself
stays on forever after one bad moment. The original tool learnt this, and AWS recommends the same: watch the **increase**.

## Not built in

- **Optional features** such as alerting, anomaly detection, asynchronous search and SQL. AWS lists alarms for them; use
  `custom_alarms`.
- **Free warm storage** and migration times, whose limits AWS does not state clearly.
- **OpenSearch Serverless**, which is a separate service with its own metrics.

## Cost

A domain with EBS disks gets 21 alarms, and one with every feature 33. Three watch a formula. At about $0.10 per
metric a month, that is roughly $2 to $4 per domain. Switch off what you do not need.
