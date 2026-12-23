# Workstream WS_10: MSK

## Workstream Overview

- **Parent Phase**: [03 More AWS Services](../phases/03_more_services.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_09

## Goals & Deliverables

- [x] MSK service with [13 alarms](../references/alarms_msk.md) for Standard and Express, and custom alarms for Serverless
- [x] Events, permissions, schema, example and documentation
- [x] Alarm definitions shared between services (`services/definitions.py`)

## Locked Decisions

- **WS10-D1: every MSK event checks all clusters in that region.** MSK announces only the start of an operation, and
  a deleted cluster no longer says which brokers it had. Accounts have few clusters. _Rejected: following one cluster._
- **WS10-D2: brokers are resources of their own**, such as `orders/1`, so that each can be configured. A pattern for the
  cluster also matches its brokers.
- **WS10-D3: a recheck repeats the whole job, and reports wait until things settle.** Otherwise one slow cluster would
  repeat the same chat message. This also applies to RDS now.
- **WS10-D4: use detailed metrics only if the cluster already has them.** _Rejected: switching them on, which costs money._

- **WS10-D5: a custom alarm for brokers that meets a serverless cluster is reported as a problem.** Silence would look
  like coverage. _Rejected: a log line only._

## Known gaps

- ~~Brokers added to a cluster waited for the weekly refresh.~~ Fixed in WS_11.
- Express brokers have throughput limits per size. AWS recommends no alarm for them, and neither do we yet.

- MSK events depend on CloudTrail being on in each region, and AWS calls their delivery best effort. The weekly refresh
  covers the rest.
- AWS's pages name two event sources for MSK, so the rules accept both.
- moto cannot list brokers or change cluster states, so the tests add that. The broker list was never seen from real AWS.
- A raised IAM connection limit is not visible to AutoAlarms. Adjust `iam_connections` if you raised it.
