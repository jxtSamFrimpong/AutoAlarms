# Phase 03: More AWS Services

## Phase Overview

- **Objective**: The services the original tool covered, each to the same standard as RDS.
- **Status**: 🔄 In Progress
- **Depends on**: Phase 02. Its first real deployment is still to come, and may change shared code.

## Workstreams Mapping

| Workstream | Name | Status |
| --- | --- | --- |
| [WS_10](../workstreams/ws10_msk.md) | MSK | ✅ Completed |
| [WS_11](../workstreams/ws11_elasticache.md) | ElastiCache | ✅ Completed |
| [WS_12](../workstreams/ws12_opensearch.md) | OpenSearch | ✅ Completed |
| WS_13 | EC2 | ⬚ Not started |

## What a new service needs

1. A catalogue of recommended alarms in `../references/`, from pages that were actually read
2. Rules as data, and discovery, in `providers/aws/services/`
3. A config schema, an example, and a table in `../references/config.md`
4. Events in `providers/aws/events.py` and the Terraform module, and read permissions
5. Tests per type of resource, for its whole life, and that a second run changes nothing
