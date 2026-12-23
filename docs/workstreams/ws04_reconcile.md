# Workstream WS_04: Reconcile Engine

## Workstream Overview

- **Parent Phase**: [01 Foundation](../phases/01_foundation.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_03

## Goals & Deliverables

- [x] `core/reconcile.py`: one operation for a whole service or a single resource, with a report
- [x] `core/ports.py`: what a provider must supply
- [x] `tests/fakes.py`: an in-memory cloud that can fail, return partial lists and be slow to get ready
- [x] Report and delete modes, skip rules, dry run
- [x] Each safety rule was broken on purpose to confirm that a test fails

## Locked Decisions

- **WS04-D1: above the deletion cap, delete nothing.** _Rejected: delete up to the cap, which would remove alarms
  bit by bit on every run after a bad listing._
- **WS04-D2: list alarms before resources.** A resource created between the two would otherwise look missing while
  its alarms look obsolete. _Rejected: the other order._
- **WS04-D3: a resource we cannot decide about keeps its alarms** (not ready, contradictory settings, unexpected
  error), and the others carry on.
- **WS04-D4: an alarm with our name but no ownership tag is reported, never overwritten.**
- **WS04-D5: skip also prevents creation**, so "leave alone" means the same thing everywhere.

## Cross-Task Contracts (for WS_05)

- `list_alarms` must raise rather than return a partial list.
- `owned` must be read reliably even just after creation: the tag search can lag, so confirm with the alarm's own
  tags before calling it not ours.
- `ExistingAlarm.spec` must round-trip: reading back what `put` wrote gives an equal spec, or every run rewrites it.
- The caller handles `Report.not_ready` by checking again later.

## Known gaps

- Removing a region from the config, or changing `alarm_prefix`, leaves the old alarms unnoticed. Handle in the
  entry point (phase 02).
