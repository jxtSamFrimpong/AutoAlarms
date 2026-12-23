# Workstream WS_06: RDS Service

## Workstream Overview

- **Parent Phase**: [02 RDS End to End](../phases/02_rds.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_05

## Goals & Deliverables

- [x] `services/rds.py`: finds instances and clusters, and works out their limits
- [x] `services/rds_rules.py`: the 22 built-in alarms as data, each with the conditions under which it applies
- [x] Formula alarms (metric math) in the alarm store
- [x] Tests per engine and role, and a test that the schema and `config.md` list the same defaults

## Locked Decisions

- **WS06-D1: limits come from the source.** Hardware from EC2, connection limits from the user's parameter group,
  otherwise AWS's formula. _Rejected: a table of instance classes, which goes stale._
- **WS06-D2: no known limit means no alarm, with a log line.** A failed lookup is different: it is an error, and
  the database keeps its alarms. _Rejected: a guessed limit, as the original tool did._
- **WS06-D3: `aurora_replica_lag` also goes on the writer**, where it has no data. Roles swap in a failover, and
  alarms should not come and go with them. Cost: one extra alarm per cluster.
- **WS06-D4: `storage_free` waits until storage autoscaling has reached its maximum.** Before that, RDS grows the
  disk itself.

## Estimates to know about

- **Connections**: AWS does not publish how much memory RDS reserves. Ours fits AWS's two approximate MySQL examples
  (about 60 on 1 GiB, about 630 on 8 GiB). A limit set by the user is exact.
- **Local storage**: taken as twice the memory. AWS's tables range from about 1.25 to 2.5 times.
- **Cluster volume**: measured against 128 TiB, though the real limit depends on the engine version.

## Permissions needed

`rds:DescribeDBInstances`, `rds:DescribeDBClusters`, `rds:DescribeDBParameters`, `ec2:DescribeInstanceTypes`.

## Known gaps

- Connection limits the user writes as a formula are not evaluated, so that alarm is skipped.
- RDS Custom, DocumentDB and Neptune are not covered.
- Multi-AZ DB clusters (not Aurora) get instance alarms only.
