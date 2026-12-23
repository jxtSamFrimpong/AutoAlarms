# ElastiCache Alarm Catalogue

> **Status**: Built 2026-12-23. AWS facts were read the same day.

Sources: [recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html) ·
[which metrics to monitor](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html) ·
[dimensions](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CloudWatchMetrics.Dimensions.html) ·
[serverless metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/serverless-metrics-events-redis.html)

AWS publishes a number for only one ElastiCache metric, engine CPU. For most others it says the threshold depends on the
application. Those marked "ours" come from field use of the original tool.

| Alarm | Metric | Default | Applies to | Source |
| --- | --- | --- | --- | --- |
| `cpu` | `CPUUtilization` | > 90%; Valkey and Redis with 1 or 2 vCPUs: 90 divided by vCPUs | Every node | AWS guidance |
| `engine_cpu` | `EngineCPUUtilization` | > 90%, optional warning at 60% | Valkey and Redis with more than 2 vCPUs | AWS |
| `memory_used` | `DatabaseMemoryUsagePercentage` | > 70% | Valkey and Redis nodes | Ours |
| `memory_pressure` | `SwapUsage` above `FreeableMemory` | yes | Valkey and Redis nodes | AWS guidance |
| `evictions` | `Evictions` | >= 1 in a minute | Valkey and Redis nodes | Ours |
| `connections` | `CurrConnections` | >= 1000 | Valkey and Redis nodes | Ours |
| `new_connections` | `NewConnections` | >= 50 in a minute | Valkey and Redis nodes | Ours |
| `replication_lag` | `ReplicationLag` | >= 50 ms | Nodes in a group with replicas | Ours |
| `traffic_managed` | `TrafficManagementActive` | on for 15 minutes | Valkey and Redis nodes | AWS guidance |
| `throttled` | `ThrottledCmds` | >= 1 in a minute, 5 times | Serverless caches | Ours |
| `storage_used` | `BytesUsedForCache` | >= 80% of your limit | Serverless caches with a storage limit | Ours |

**Likely to need tuning**: `evictions`, `memory_used`, `connections` and `new_connections`. A cache that is meant to be full
will trigger the first two. [`config/examples/elasticache.yaml`](../../config/examples/elasticache.yaml) shows how to switch
them off for one cache.

## Good to know

- Valkey and Redis do most work on **one core**. On a two-core node the CPU reads 50% when that core is full, which is why
  small nodes get 45%.
- Serverless caches use the dimension `clusterId`, not `CacheClusterId`.
- Memcached nodes only get `cpu`. Evictions are normal there, and AWS gives no other number.
