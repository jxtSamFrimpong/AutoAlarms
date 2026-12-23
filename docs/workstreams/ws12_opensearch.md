# Workstream WS_12: OpenSearch

## Workstream Overview

- **Parent Phase**: [03 More AWS Services](../phases/03_more_services.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_11

## Goals & Deliverables

- [x] OpenSearch service with [33 alarms](../references/alarms_opensearch.md), chosen by the features a domain uses
- [x] Events, permissions, schema, example and documentation
- [x] A shared base for services that are checked a region at a time (`services/regional.py`)

## Locked Decisions

- **WS12-D1: the node alarm uses 15 minutes instead of AWS's day.** _Rejected: AWS's period, which fires for a day after
  every scale-up._
- **WS12-D2: a busy domain with no endpoint is new; a busy domain with one is being changed.** New domains wait, changing
  ones keep their alarms up to date and are checked again.
- **WS12-D3: features the domain does not use get no alarms**, instead of alarms without data.

## Known gaps

- `server_errors` uses the metric `OpenSearchRequests`. AWS says it was called `ElasticsearchRequests` before. If a domain
  still publishes only the old name, this alarm has no data. Check on a real Elasticsearch domain.
- Large changes can take longer than the two hours we keep checking. The thresholds are already right by then, because AWS
  reports the new settings from the start.
