# Phase 01: Foundation

## Phase Overview

- **Objective**: A locked design, a validated config format, and a tested reconcile engine that needs no cloud.
- **Status**: ✅ Completed 2026-12-23
- **Depends on**: None

---

## Goals

### Core engine

- [x] Models for resources, alarms and changes, each carrying a target (account and region)
- [x] Selectors: tags, labels and name patterns, with include and exclude
- [x] Reconcile with ownership, stable identity, deletion cap and dry run
- [x] In-memory provider that proves the engine without a cloud

### Deployment & configuration

- [x] Config schema, with clear errors for typos and bad values

### Testing & Quality

- [x] Green gate and CI running on every pull request
- [x] Tests for invariants 1 to 6 in `../references/design.md`

---

## Assumptions This Phase Rests On

| Assumption | Risk if false | De-risked by | Status |
| --- | --- | --- | --- |
| Owned alarms can be found by tag through the Resource Groups Tagging API | Fall back to a name prefix | moto trial | ✅ Works in moto |
| New alarms appear in tag lookups quickly enough for reconcile | Combine tag lookup with name prefix | Cannot be tested without AWS, so alarms the search misses are asked directly | ✅ Handled |
| One provider interface fits single resources and clusters with members | Rework the interface before phase 02 | WS_04 tests with nested resources | ⬚ Clusters still to be tried in phase 02 |

---

## Out of Scope

- Real AWS services and notification channels → phases 02 and 03
- Dashboards → phase 04; GCP and Azure → phase 06

---

## Workstreams Mapping

| Workstream | Name | Status | Plan |
| --- | --- | --- | --- |
| WS_01 | Design lock and config schema | ✅ Completed | [link](../workstreams/ws01_design_and_config.md) |
| WS_02 | Project bootstrap, green gate and CI | ✅ Completed | [link](../workstreams/ws02_project_bootstrap.md) |
| WS_03 | Models, config loading and selectors | ✅ Completed | [link](../workstreams/ws03_config_engine.md) |
| WS_04 | Reconcile engine with in-memory provider | ✅ Completed | [link](../workstreams/ws04_reconcile.md) |
| WS_05 | CloudWatch alarm store, tested with moto | ✅ Completed | [link](../workstreams/ws05_aws_alarms.md) |

---

## Success Criteria

- [x] Reconciling the in-memory provider twice makes zero changes the second time
- [x] A simulated listing failure deletes nothing
- [x] An invalid config file fails with a message naming the file and field
