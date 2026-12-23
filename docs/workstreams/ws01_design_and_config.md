# Workstream WS_01: Design Lock and Config Schema

## Workstream Overview

- **Parent Phase**: [01 Foundation](../phases/01_foundation.md)
- **Status**: ❌ Blocked on OD-1 to OD-6
- **Dependencies**: The user's answers to the open decisions

---

## Goals & Deliverables

- **Lock the architecture**
  - Deliverable: `docs/references/design.md` marked as binding, with no open decisions left
- **Define the config format**
  - Deliverable: a schema for the global and per-service files, with valid and invalid examples
- **Catalogue recommended alarms for the first service**
  - Deliverable: `docs/references/alarms_<service>.md`, with metric, unit, threshold, source link, and
    whether the provider gives a number

---

## Why This Workstream Matters

The config format is a public contract: once people use it, changing it breaks them. Everything after
this workstream depends on the format and on the invariants.

---

## Locked Decisions

_(None yet.)_

---

## Task Breakdown

| Task | Description | Status |
| --- | --- | --- |
| T1 | Record the user's decisions and lock `design.md` | ❌ Blocked |
| T2 | Settle selector semantics, override precedence, file storage and secret references | ⬚ Not started |
| T3 | Write the config schema with valid and invalid examples | ⬚ Not started |
| T4 | Catalogue recommended alarms for the first service, from primary sources | ⬚ Not started |

T1 comes first. T3 needs T2. T4 can run alongside T2 and T3.

---

## Success & Evaluation Criteria

- [ ] No open decision blocks WS_02 to WS_04
- [ ] Every example file validates or fails as intended
- [ ] Every catalogued threshold links to a page that was actually read

---

## Known Pitfalls & Implementation Notes

- Check metric **units** as well as thresholds (legacy bug L1).
- `docs.aws.amazon.com` was blocked by the cloud session's network policy on 2026-12-23. T4 needs that
  host allowed, or a session that can reach it.
