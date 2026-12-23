# Phase 02: RDS End to End

## Phase Overview

- **Objective**: Someone can deploy AutoAlarms with Terraform and get correct alarms and chat messages for RDS.
- **Status**: 🔄 Built; waiting for the first real deployment
- **Depends on**: Phase 01

## Goals

- [x] RDS service: discovery, engine-aware rules and unit conversion
- [x] Entry point: events, weekly refresh and config changes, through a queue
- [x] Teams and Slack messages when alarms fire, and run reports
- [x] Terraform module

## Assumptions This Phase Rests On

| Assumption | Risk if false | De-risked by | Status |
| --- | --- | --- | --- |
| Clusters and their instances fit the service interface | Rework the interface | WS_06 | ✅ They fit |
| Totals exist for local storage, network bandwidth and volume limit | Change those three alarms to absolute values | WS_06 | ✅ Bandwidth is exact; the other two are estimates |
| RDS events arrive in the documented form | Missed updates until the weekly refresh | Documented samples, then the first real deployment | ⬚ |

## Workstreams Mapping

| Workstream | Name | Status |
| --- | --- | --- |
| [WS_06](../workstreams/ws06_rds_service.md) | RDS service: discovery, rules, conversion | ✅ Completed |
| [WS_07](../workstreams/ws07_triggers.md) | Entry point: triggers, queue, rechecks | ✅ Completed |
| [WS_08](../workstreams/ws08_messages.md) | Messages: Teams, Slack, Discord and Telegram | ✅ Completed |
| [WS_09](../workstreams/ws09_terraform.md) | Terraform module, tested against moto | ✅ Completed |

## Success Criteria

- [x] A test for every supported engine and role shows exactly the alarms in `../references/alarms_rds.md`
- [x] Creating, resizing and deleting a database in moto leads to the right alarms
- [ ] The first real deployment behaves the same, checked by the user
