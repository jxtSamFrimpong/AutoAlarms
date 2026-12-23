# Workstream WS_11: ElastiCache

## Workstream Overview

- **Parent Phase**: [03 More AWS Services](../phases/03_more_services.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_10

## Goals & Deliverables

- [x] ElastiCache service with [11 alarms](../references/alarms_elasticache.md) for Valkey, Redis, Memcached and serverless
- [x] Events, permissions, schema, example and documentation
- [x] **Fix for MSK**: a cluster that is being updated is checked again, so added brokers are noticed

## Locked Decisions

- **WS11-D1: a resource can be changing and still usable.** Its alarms are kept up to date, and the job runs again until
  the change is done. _Rejected: treating it as ready, which missed brokers added to MSK clusters._
- **WS11-D2: tags are read from ElastiCache itself, one resource at a time.** While it refuses to list them, the resource's
  alarms stay as they are. _Rejected: the tag search, which can lag and make a cache look untagged._
- **WS11-D3: every event checks the whole region**, as for MSK.
- **WS11-D4: where AWS gives no number, use the original tool's**, as decided for all services.

## Known gaps

- Events depend on CloudTrail, plus three events ElastiCache sends itself. The weekly refresh covers the rest.
- Reading tags takes one call per cache, so accounts with hundreds of caches will have slower runs.
- moto cannot emulate serverless caches, so those tests use hand-made descriptions based on AWS's API model.
