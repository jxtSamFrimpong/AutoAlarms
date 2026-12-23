# Phase 01: Foundation

## Phase Overview

- **Objective**: A locked design, a validated config format, and a tested reconcile engine that needs no cloud.
- **Status**: In Progress
- **Depends on**: None

---

## Goals

### Core engine

- [ ] Models for resources, alarms and changes, each carrying a target (account and region)
- [ ] Selectors: tags, labels and name patterns, with include and exclude
- [ ] Reconcile with ownership, stable identity, deletion cap and dry run
- [ ] In-memory provider that proves the engine without a cloud

### Deployment & configuration

- [ ] Config schema, with clear errors for typos and bad values

### Testing & Quality

- [ ] Green gate and CI running on every pull request
- [ ] Tests for invariants 1 to 6 in `../references/design.md`

---

## Assumptions This Phase Rests On

| Assumption | Risk if false | De-risked by | Status |
| --- | --- | --- | --- |
| Owned alarms can be found by tag through the Resource Groups Tagging API | Fall back to a name prefix | WS_05 spike | ⬚ |
| New alarms appear in tag lookups quickly enough for reconcile | Combine tag lookup with name prefix | WS_05 spike | ⬚ |
| One provider interface fits single resources and clusters with members | Rework the interface before phase 02 | WS_04 tests with nested resources | ⬚ |

---

## Out of Scope

- Real AWS services and notification channels → phases 02 and 03
- Dashboards → phase 04; GCP and Azure → phase 06

---

## Workstreams Mapping

| Workstream | Name | Status | Plan |
| --- | --- | --- | --- |
| WS_01 | Design lock and config schema | ✅ Completed | [link](../workstreams/ws01_design_and_config.md) |
| WS_02 | Project bootstrap, green gate and CI | 🔄 In Progress | [link](../workstreams/ws02_project_bootstrap.md) |
| WS_03 | Models, config loading and selectors | ⬚ Not started | To write |
| WS_04 | Reconcile engine with in-memory provider | ⬚ Not started | To write |
| WS_05 | AWS feasibility spike | ⬚ Not started | To write; needs an AWS test account |

---

## Success Criteria

- [ ] Reconciling the in-memory provider twice makes zero changes the second time
- [ ] A simulated listing failure deletes nothing
- [ ] An invalid config file fails with a message naming the file and field
