# MSK Alarm Catalogue

> **Status**: Built 2026-12-23 from AWS's documentation, read the same day.

Sources: [recommended alarms](https://docs.aws.amazon.com/msk/latest/developerguide/bestpractices-cw-alarms.html) ·
[Standard metrics](https://docs.aws.amazon.com/msk/latest/developerguide/metrics-details.html) ·
[Express metrics](https://docs.aws.amazon.com/msk/latest/developerguide/metrics-details-express.html) ·
[partitions per broker](https://docs.aws.amazon.com/msk/latest/developerguide/bestpractices.html#partitions-per-broker) ·
[quotas](https://docs.aws.amazon.com/msk/latest/developerguide/limits.html)

All thresholds are AWS's, except the two IAM ones, where AWS gives a formula. Every alarm needs 3 of 3 datapoints.

| Alarm | Metric | Threshold | Period | Applies to |
| --- | --- | --- | --- | --- |
| `offline_partitions` | `OfflinePartitionsCount` | >= 1 | 1 min | Standard clusters |
| `cpu` | `CpuUser` + `CpuSystem` | >= 60% | 5 min | Every broker |
| `partitions` | `PartitionCount` | >= AWS's recommendation for the size | 5 min | Every broker |
| `under_min_isr` | `UnderMinIsrPartitionCount` | >= 1 | 1 min | Standard brokers |
| `disk_used` | `KafkaDataLogsDiskUsed` | >= 80% | 5 min | Standard brokers |
| `heap_memory` | `HeapMemoryAfterGC` | >= 60% | 5 min | Standard brokers |
| `cpu_credits` | `CPUCreditBalance` | <= 100 | 5 min | `t3` brokers |
| `request_handler_idle` | `RequestHandlerAvgIdlePercent` | <= 0.3 | 5 min | Standard, detailed monitoring |
| `network_processor_idle` | `NetworkProcessorAvgIdlePercent` | <= 0.3 | 5 min | Standard, detailed monitoring |
| `file_descriptors` | `KafkaFileDescriptorsUsagePercent` | > 80% | 5 min | Standard, detailed monitoring |
| `memory_mapped_files` | `KafkaMemoryMappedFilesUsagePercent` | > 80% | 5 min | Standard, detailed monitoring |
| `iam_connections` | `ClientConnectionCount` (IAM) | >= 80% of 3000 | 1 min | Brokers with IAM sign-in |
| `iam_connection_rate` | `ConnectionCreationRate` | >= 80% of 100 a second (4 on `t3`) | 1 min | IAM sign-in, detailed monitoring |

**Detailed monitoring** means the cluster's monitoring level is `PER_BROKER` or higher. MSK charges for those metrics, so
AutoAlarms uses them if they are there and never turns them on.

## Not built in

- **Consumer lag** (`SumOffsetLag`): AWS says the threshold depends on the application. Use a custom alarm, as in
  [`config/examples/msk.yaml`](../../config/examples/msk.yaml).
- **Volume throughput**: AWS recommends 80% of what the volume can do, which the API does not show for every cluster.
- **Serverless clusters** publish few metrics, so they only get custom alarms.

## Compared with the original tool

It had three alarms: CPU at 60%, disk at 60% and heap at 60%. Disk is now AWS's 80%. An earlier warning can be switched
on for any alarm.
