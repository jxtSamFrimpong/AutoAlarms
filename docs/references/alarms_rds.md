# RDS Alarm Catalogue

> **Status**: Draft for WS_01 T4. AWS facts were read on 2026-12-23. Values in the "AutoAlarms" tier are
> **proposed** and need the user's agreement.

Sources: [recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html#RDS) ·
[RDS metrics](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-metrics.html) ·
[Aurora metrics](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.AuroraMonitoring.Metrics.html) ·
[connection limits](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_Limits.html) ·
[RDS events](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_Events.Messages.html)

## Where each threshold comes from

- **AWS**: AWS publishes the number.
- **AWS guidance**: AWS gives a formula or range; we pick a point in it.
- **AutoAlarms**: AWS gives nothing; the value is ours, taken from field use of the original tool, and is
  labelled as such in the alarm description.

## Every engine

Period is 60 seconds. "N/N" is datapoints to alarm / evaluation periods.

| Metric | Unit | Applies to | Threshold | N/N | Tier | Caveats |
| --- | --- | --- | --- | --- | --- | --- |
| `CPUUtilization` | Percent | All | > 90 | 5/5 | AWS | Original tool used 60 and 80 |
| `DatabaseConnections` | Count | All except SQL Server by default | > 90% of max | 5/5 | AWS guidance (90-95%) | Max depends on engine; see below |
| `FreeableMemory` | Bytes | All | < 25% of memory; Aurora < 5% | 15/15 | AWS guidance | Original tool used 10% and 5% |
| `ReadLatency`, `WriteLatency` | **Seconds** | All | p90 > 0.020 | 5/5 | AWS guidance | Percentiles use `ExtendedStatistic` |
| `EBSByteBalance%` | Percent | All except Aurora PostgreSQL | < 10 | 3/3 | AWS | |
| `EBSIOBalance%` | Percent | All except Aurora | < 10 | 3/3 | AWS | |
| `DBLoad` | Count | Performance Insights on, not serverless | > vCPU count | 15/15 | AWS guidance | |

## RDS only (not Aurora)

| Metric | Unit | Applies to | Threshold | N/N | Tier | Caveats |
| --- | --- | --- | --- | --- | --- | --- |
| `FreeStorageSpace` | Bytes | All RDS engines | Minimum < 10% of allocated | 5/5 | AWS guidance | AWS advises against it with storage autoscaling. Aurora does not list this metric |
| `ReplicaLag` | Seconds | Read replicas | Maximum > 60 | 10/10 | AWS | -1 means replication is inactive. An idle PostgreSQL source can report up to 5 minutes of lag, so 60 may be noisy |
| `BinLogDiskUsage` | **Bytes** | MySQL, MariaDB | 80% of allocated | 2/2 | AutoAlarms | Original tool compared bytes with "80 percent" |

## PostgreSQL and Aurora PostgreSQL

| Metric | Unit | Threshold | N/N | Tier | Caveats |
| --- | --- | --- | --- | --- | --- |
| `MaximumUsedTransactionIDs` | Count | > 1,000,000,000 | 1/1 | AWS | |
| `OldestReplicationSlotLag` | Bytes | > 10 GiB | 1/1 | AutoAlarms | Only meaningful with replication slots |

## Aurora

| Metric | Dimensions | Applies to | Threshold | N/N | Tier |
| --- | --- | --- | --- | --- | --- |
| `BufferCacheHitRatio` | Instance | Both | < 80 | 10/10 | AWS |
| `FreeLocalStorage` | Instance | Both, not serverless v2 | < 10-20% of local storage | 5/5 | AWS guidance |
| `EngineUptime` | Cluster, `Role=WRITER` | Both | <= 0 | 2/2 | AWS |
| `StorageNetworkThroughput` | Cluster, `Role=WRITER` | Both | > 80-90% of bandwidth | 5/5 | AWS guidance |
| `AuroraVolumeBytesLeftTotal` | Cluster | Aurora MySQL | < 10-20% of the limit | 5/5 | AWS guidance |
| `AuroraBinlogReplicaLag` | Cluster, `Role=WRITER` | Aurora MySQL | <= -1 (error state) | 2/2 | AWS |
| `RollbackSegmentHistoryListLength` | Instance | Aurora MySQL | > 1,000,000 | 5/5 | AWS |
| `BlockedTransactions` | Instance | Aurora MySQL | > 5% of active transactions | 5/5 | AWS guidance |
| `AuroraReplicaLag` (**milliseconds**) | Instance | Replicas, both | > 1000 | 2/2 | AutoAlarms |

## Engine caveats

**Default connection limits differ by engine**, and the class memory in the formula is less than the advertised memory:

| Engine | Parameter | Default |
| --- | --- | --- |
| PostgreSQL | `max_connections` | LEAST(memory/9531392, 5000) |
| MySQL | `max_connections` | memory/12582880, capped at 16,000 |
| MariaDB 10.5+ | `max_connections` | LEAST(memory/25165760, 12000) |
| Oracle | `processes` | LEAST(memory/9868951, 20000) |
| SQL Server | `user connections` | 0, meaning unlimited: no percentage is possible, so skip unless the user sets a number |

- **SQL Server**: AWS does not list `SwapUsage` for it. `FailedSQLServerAgentJobsCount` exists only for it.
- **DocumentDB and Neptune** share the RDS API but are separate services. The RDS plugin must skip them.

## What this means for the design

A rule needs more than an engine name. Each rule declares conditions on: engine, role (standalone, writer,
reader, replica), level (instance or cluster) and features (serverless, Performance Insights, storage
autoscaling). Supported combinations become a test matrix.

## Triggers

RDS publishes its own events when work has **finished**, unlike API-call events, which arrive when it starts:

| Event | Meaning |
| --- | --- |
| `RDS-EVENT-0005` / `RDS-EVENT-0170` | Instance / cluster created |
| `RDS-EVENT-0003` / `RDS-EVENT-0171` | Instance / cluster deleted |
| `RDS-EVENT-0014` | Instance class change finished |
| `RDS-EVENT-0017`, `RDS-EVENT-0218` | Storage change finished (manual, autoscaling) |
| `RDS-EVENT-0092` | Parameter group updated (may change the connection limit) |

## Open for the user

1. **Warning tier**: AWS gives one number per metric. Keep an optional earlier warning from the original
   tool (e.g. CPU 80), off by default?
2. **Memory**: AWS suggests 25% free, which busy databases often go below by design. Use 25%, or the
   original 10%?
3. **PostgreSQL replica lag**: keep AWS's 60 seconds, or use the original 300 to avoid idle false alarms?
