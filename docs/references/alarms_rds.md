# RDS Alarm Catalogue

> **Status**: 🔒 Agreed 2026-12-23. AWS facts were read the same day.

Sources: [recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html#RDS) ·
[RDS metrics](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-metrics.html) ·
[Aurora metrics](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.AuroraMonitoring.Metrics.html) ·
[connection limits](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_Limits.html) ·
[RDS events](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_Events.Messages.html)

## Where each threshold comes from

- **AWS**: AWS publishes the number.
- **AWS guidance**: AWS gives a formula or range; we pick a point in it.
- **AutoAlarms**: the value is ours, from field use of the original tool, either because AWS gives nothing or
  because we chose to differ. It is labelled as ours in the alarm description.

## Every engine

Period is 60 seconds. "N/N" is datapoints to alarm / evaluation periods.

| Metric | Unit | Applies to | Threshold | N/N | Tier | Caveats |
| --- | --- | --- | --- | --- | --- | --- |
| `CPUUtilization` | Percent | All | > 90 | 5/5 | AWS | Optional warning at 80 |
| `DatabaseConnections` | Count | All except SQL Server by default | > 90% of max | 5/5 | AWS guidance (90-95%) | Max depends on engine; see below |
| `FreeableMemory` | Bytes | All | < 10% of memory; Aurora < 5% | 15/15 | AutoAlarms; Aurora is AWS guidance | AWS suggests 25%, which healthy databases often go below by caching |
| `ReadLatency`, `WriteLatency` | **Seconds** | All | p90 > 0.020 | 5/5 | AWS guidance | Percentiles use `ExtendedStatistic` |
| `EBSByteBalance%` | Percent | All except Aurora PostgreSQL | < 10 | 3/3 | AWS | |
| `EBSIOBalance%` | Percent | All except Aurora | < 10 | 3/3 | AWS | |
| `DBLoad` | Count | Performance Insights on, not serverless | > vCPU count | 15/15 | AWS guidance | |

## RDS only (not Aurora)

| Metric | Unit | Applies to | Threshold | N/N | Tier | Caveats |
| --- | --- | --- | --- | --- | --- | --- |
| `FreeStorageSpace` | Bytes | All RDS engines | Minimum < 10% of allocated | 5/5 | AWS guidance | AWS advises against it with storage autoscaling. Aurora does not list this metric |
| `ReplicaLag` | Seconds | Read replicas | Maximum > 60; PostgreSQL > 300 | 10/10 | AWS; PostgreSQL is AutoAlarms | -1 means replication is inactive. An idle PostgreSQL source can report up to 5 minutes of lag |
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
| `AuroraReplicaLag` (**milliseconds**) | Instance | Both, in clusters with readers | > 1000 | 2/2 | AutoAlarms |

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

## How percentages become numbers

| Percent of | Taken from |
| --- | --- |
| Memory, vCPUs, network bandwidth | EC2's description of the instance class; for serverless, 2 GiB per maximum ACU |
| Allocated storage | The database itself |
| Connections | The user's parameter group, otherwise the default formula above, less an estimate of RDS's own memory |
| Local storage | Estimated as twice the memory |
| Cluster volume | 128 TiB |

If a limit is unknown, the alarm is not created and the log says so. The estimates are explained in
[WS_06](../workstreams/ws06_rds_service.md).

## Warnings

Every rule can have a second, earlier alarm with severity `warning`. Warnings are off by default.
