# Workstream WS_01: Design Lock and Config Schema

## Workstream Overview

- **Parent Phase**: [01 Foundation](../phases/01_foundation.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: None

---

## Goals & Deliverables

- **Lock the architecture**
  - Deliverable: `docs/references/design.md` marked as binding, with no open decisions left
- **Define the config format**
  - Deliverable: a schema for the global and per-service files, with valid and invalid examples
- **Catalogue recommended alarms for the first service**
  - Deliverable: `docs/references/alarms_rds.md`, with metric, unit, threshold, source link, and
    whether the provider gives a number

---

## Why This Workstream Matters

The config format is a public contract: once people use it, changing it breaks them. Everything after
this workstream depends on the format and on the invariants.

---

## Locked Decisions

Project-wide decisions are in `.claude/CLAUDE.md`. None specific to this workstream yet.

---

## Task Breakdown

| Task | Description | Status |
| --- | --- | --- |
| T1 | Record the user's decisions and lock `design.md` | ✅ Completed |
| T2 | Settle selector semantics, override precedence, file storage and secret references | ✅ [Completed](../archive/tasks/TASK_WS01_T3.md) |
| T3 | Write the config schema with valid and invalid examples | ✅ [Completed](../archive/tasks/TASK_WS01_T3.md) |
| T4 | Catalogue recommended alarms for RDS, from primary sources | ✅ [Completed](../references/alarms_rds.md) |

T1 comes first. T3 needs T2. T4 can run alongside T2 and T3.

---

## Success & Evaluation Criteria

- [x] No open decision blocks WS_02 to WS_04
- [x] Every example file validates or fails as intended
- [x] Every catalogued threshold links to a page that was actually read

---

## Known Pitfalls & Implementation Notes

- Check metric **units** as well as thresholds (legacy bug L1).
- AWS docs are reachable from the `autoalarms` cloud environment, not from the default one.
