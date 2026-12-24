# Configuration

> **Status**: 🔒 Locked 2026-12-23. This is a public contract; changes must stay compatible within `version: 1`.

One global file, `autoalarms.yaml`, plus one per service, such as `rds.yaml`. A service without a file is off.
Examples are in `config/examples/`, schemas in `src/autoalarms/schemas/`. Editors that support JSON Schema can
autocomplete from them.

## Smallest useful setup

```yaml
# autoalarms.yaml          # rds.yaml
version: 1                 version: 1
regions: [eu-west-1]       enabled: true
```

That covers every RDS database in one region with the default alarms. Add channels to be notified.

## Choosing resources

| Condition | Matches | Example |
| --- | --- | --- |
| `name` | Resource name | `["payments-*"]` |
| `tags` | Tag values; `["*"]` means any value | `{ env: [prod, staging] }` |
| `engine` | Engine (not for MSK or EC2) | `[postgres]` |
| `broker_type` | `standard`, `express` or `serverless` (MSK only) | `[standard]` |
| `regions` | Region | `[eu-west-1]` |

1. Within one entry, **every** condition must match. Within one condition, **any** listed value may match.
2. A resource is covered if **any** `include` entry matches. No `include` means all of them.
3. `exclude` always wins.
4. A resource tagged `autoalarms = ignore` is never covered, whatever the config says.
5. Patterns use `*` and `?`. Matching is case-sensitive, like AWS tags.
6. When a resource stops matching, its alarms become obsolete (see below).
7. For Aurora, a cluster and its instances are matched separately.
8. For MSK, a cluster's name and tags also match its brokers. Name one broker as `orders/1`.
9. For ElastiCache, a replication group's name and tags also match its nodes, such as `shop-001`.
10. For EC2, `name` matches the instance ID, the Name tag, or the auto scaling group it belongs to.

## Choosing alarms

Settings merge field by field, each layer over the one before:

1. Built-in defaults, which already vary by engine
2. `alarms` and `custom_alarms` in the service file
3. Each matching `overrides` entry, in order, so later entries win

To treat **one resource** differently, match its exact name, and put that entry last:

```yaml
overrides:
  - match: { name: ["orders-db"] } # add regions if the name exists in several
    alarms:
      cpu: { threshold: 95 }
    custom_alarms:
      deadlocks: { threshold: 5 }
```

Overrides can change or switch off any alarm, including custom ones, but not which metric a custom alarm
watches. They cannot bring back an excluded resource. An alarm that does not apply to a
database is skipped and logged. If `custom_alarms` names a metric the database does not publish, the alarm is
still created and stays without data.

### RDS alarms

Thresholds use the unit below, not CloudWatch's. AutoAlarms converts them, which avoids the old
seconds-versus-milliseconds bug. Sources and engine rules are in [alarms_rds.md](alarms_rds.md).

| Alarm | Unit | Default | Suggested warning |
| --- | --- | --- | --- |
| `cpu` | percent | 90 | 80 |
| `connections` | percent of the maximum | 90 |  |
| `memory_free` | percent of memory | 10; Aurora 5 |  |
| `read_latency` | milliseconds | 20 |  |
| `write_latency` | milliseconds | 20 |  |
| `ebs_byte_balance` | percent | 10 |  |
| `ebs_io_balance` | percent | 10 |  |
| `db_load` | percent of vCPUs | 100 |  |
| `storage_free` | percent of allocated storage | 10 |  |
| `replica_lag` | seconds | 60; PostgreSQL 300 |  |
| `binlog_usage` | percent of allocated storage | 80 |  |
| `transaction_ids` | count | 1,000,000,000 |  |
| `replication_slot_lag` | GiB | 10 |  |
| `buffer_cache_hit` | percent | 80 |  |
| `local_storage_free` | percent of local storage | 10 |  |
| `engine_uptime` | seconds | 0 |  |
| `storage_network_throughput` | percent of bandwidth | 80 |  |
| `volume_free` | percent of the volume limit | 10 |  |
| `binlog_replication_error` | lag value; -1 means error | -1 |  |
| `undo_history_length` | count | 1,000,000 |  |
| `blocked_transactions` | percent of active transactions | 5 |  |
| `aurora_replica_lag` | milliseconds | 1,000 |  |

### MSK alarms

| Alarm | Unit | Default | On each |
| --- | --- | --- | --- |
| `offline_partitions` | count | 1 | cluster |
| `cpu` | percent | 60 | broker |
| `partitions` | percent of AWS's recommendation | 100 | broker |
| `under_min_isr` | count | 1 | broker |
| `disk_used` | percent | 80 | broker |
| `heap_memory` | percent | 60 | broker |
| `cpu_credits` | credits | 100 | broker |
| `request_handler_idle` | percent | 30 | broker |
| `network_processor_idle` | percent | 30 | broker |
| `file_descriptors` | percent | 80 | broker |
| `memory_mapped_files` | percent | 80 | broker |
| `iam_connections` | percent of the limit | 80 | broker |
| `iam_connection_rate` | percent of the limit | 80 | broker |

Some of these apply only to certain clusters. Sources and conditions are in [alarms_msk.md](alarms_msk.md).

Custom alarms are for each broker unless they say `level: cluster`. Serverless clusters have no brokers, so AutoAlarms
reports any custom alarm that misses one. If that is intended, switch the alarm off there:

```yaml
overrides:
  - match: { broker_type: [serverless] }
    custom_alarms: { broker_only_alarm: { enabled: false } }
```

### ElastiCache alarms

| Alarm | Unit | Default | On each |
| --- | --- | --- | --- |
| `cpu` | percent | 90; 45 on small Valkey and Redis nodes | node |
| `engine_cpu` | percent | 90 | node |
| `memory_used` | percent | 70 | node |
| `memory_pressure` | 1 means yes | 1 | node |
| `evictions` | count per minute | 1 | node |
| `connections` | count | 1,000 | node |
| `new_connections` | count per minute | 50 | node |
| `replication_lag` | milliseconds | 50 | node |
| `traffic_managed` | 1 means yes | 1 | node |
| `throttled` | count per minute | 1 | serverless |
| `storage_used` | percent of your limit | 80 | serverless |

Some of these apply only to certain engines and sizes. Sources and conditions are in
[alarms_elasticache.md](alarms_elasticache.md). Custom alarms are for each node unless they say `level: serverless`.

### OpenSearch alarms

| Alarm | Unit | Default |
| --- | --- | --- |
| `status_red` | 1 means yes | 1 |
| `status_yellow` | 1 means yes | 1 |
| `writes_blocked` | 1 means yes | 1 |
| `nodes` | percent of expected nodes | 100 |
| `snapshot_failed` | count | 1 |
| `storage_free` | percent of a node's disk | 25 |
| `throughput_throttled` | 1 means yes | 1 |
| `iops_throttled` | 1 means yes | 1 |
| `read_latency` | milliseconds | 1,000 |
| `write_latency` | milliseconds | 1,000 |
| `cpu` | percent | 80 |
| `jvm_memory` | percent | 95 |
| `old_gen_memory` | percent | 80 |
| `shards` | percent of AWS's recommendation | 100 |
| `server_errors` | percent of requests | 10 |
| `write_queue` | count | 100 |
| `search_queue` | count | 500 |
| `search_queue_peak` | count | 5,000 |
| `writes_rejected` | increase per minute | 1 |
| `searches_rejected` | increase per minute | 1 |
| `master_cpu` | percent | 50 |
| `master_jvm_memory` | percent | 95 |
| `master_old_gen_memory` | percent | 80 |
| `master_unreachable` | 1 means reachable | 1 |
| `key_disabled` | 1 means yes | 1 |
| `key_lost` | 1 means yes | 1 |
| `warm_cpu` | percent | 80 |
| `warm_jvm_memory` | percent | 95 |
| `warm_old_gen_memory` | percent | 80 |
| `warm_queue` | count | 20 |
| `warm_failed` | count | 1 |
| `cold_queue` | count | 20 |
| `cold_failed` | count | 1 |

Some of these apply only to domains with master nodes, warm or cold storage, or encryption. Sources and conditions are in
[alarms_opensearch.md](alarms_opensearch.md).

### EC2 alarms

| Alarm | Unit | Default | On each |
| --- | --- | --- | --- |
| `cpu` | percent | 80 | instance and group |
| `status_system` | 1 means yes | 1 | instance |
| `status_instance` | 1 means yes | 1 | instance |
| `status_disks` | 1 means yes | 1 | instance |
| `status_performance` | 1 means yes | 1 | instance |
| `cpu_credits` | minutes at full speed | 10 | instance |
| `group_capacity` | 1 means yes | 1 | group |
| `memory` | percent used | 80 | instance, with the CloudWatch agent |
| `swap` | percent used | 50 | instance, with the CloudWatch agent |
| `disk_used` | percent used | 80 | disk, with the CloudWatch agent |
| `disk_inodes` | percent free | 10 | disk, with the CloudWatch agent |

The agent alarms appear on instances that already send those metrics; nothing is installed. To leave out one disk everywhere,
use `reconcile.skip` with its `path`. For anything else the agent sends, name its namespace, and the rest is looked up:

```yaml
custom_alarms:
  nginx_gone:
    namespace: CWAgent
    metric: procstat_lookup_pid_count
    dimensions: { exe: nginx }
    statistic: Minimum
    comparison: "<"
    threshold: 1
```

Sources and conditions are in [alarms_ec2.md](alarms_ec2.md). Custom alarms are for each instance unless they say `level: group`.

**Instances in an auto scaling group** get no alarms of their own, because groups replace them all the time. The group has alarms
instead. To have both, write `include_group_members: true` at the top level of `ec2.yaml`.

### All services

`warning` stays off until it says `enabled: true`, and needs a threshold unless the table suggests one.
Changing only `evaluation_periods` makes every datapoint in the new window count. `custom_alarms` use CloudWatch's own unit
and default to 5 of 5 one-minute datapoints.

## Obsolete and skipped alarms

These go in `autoalarms.yaml`:

```yaml
reconcile:
  obsolete_alarms: report # or delete
  skip:
    - name: ["*/legacy-*"]
    - metrics: [CPUUtilization]
      dimensions: { DBInstanceIdentifier: ["reporting-*"] }
```

An alarm is **obsolete** when AutoAlarms made it and nothing needs it: its resource is gone or excluded, or the
alarm was switched off.

- `report` (default) lists obsolete alarms and leaves them in place. This includes alarms of a resource that was
  just deleted.
- `delete` removes them. If one run finds more than `safety.max_deletions_per_run` for a service in a region, it
  deletes none and reports the problem.

New and changed alarms are written in both modes. To change nothing at all, use `safety.dry_run: true`.

**`skip`** leaves matching alarms completely alone: never created, updated or deleted. Conditions are `name`,
`metrics`, `dimensions` and `tags` of the **alarm**, and work like the resource conditions above. Alarm names look
like `autoalarms/rds/instance/orders-db/cpu/critical`.

**Before you remove a region** from `regions`, remember that AutoAlarms stops looking there, so existing alarms stay
behind. Exclude that region with `select.exclude` in `delete` mode first.

AutoAlarms never touches alarms it did not create, with or without a skip rule.

## Notifications

`notify` maps each severity to channel names. A service file replaces the global list for the severities it
names. You are told when an alarm fires and when it recovers. Alarms muted in CloudWatch stay quiet.

`notify.reports` chooses who hears about AutoAlarms' own work: obsolete and deleted alarms, and problems. Without
it, reports go to the `warning` channels. Runs with nothing to say send nothing.

Channels hold **references** to secrets (`ssm:` or `secretsmanager:`), never the secret.

## Checked when the config loads

The schema catches typos, wrong types and inline secrets. These are checked in code, some of them per resource because defaults vary by engine:

- Every channel named in `notify` exists
- No custom alarm reuses the name of a built-in one
- Every custom alarm named in `overrides` is defined in `custom_alarms`
- `datapoints_to_alarm` is not above `evaluation_periods`
- A warning has a threshold, and it is on the earlier side of the critical one

Quote tag values such as `"yes"`, `"true"` and `"123"`: YAML turns them into other types, and the schema
rejects those.

## Where it lives

Users keep the files in their own repository. The Terraform module uploads them to a private S3 bucket, and a
change there triggers a reconcile. A file that fails validation is refused, and nothing is changed.
