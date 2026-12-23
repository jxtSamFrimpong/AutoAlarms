# TASK_WS01_T3: Config Format (covers T2 and T3)

## Context

- **Workstream**: WS_01 (Design lock and config schema)
- **Plan reference**: `docs/workstreams/ws01_design_and_config.md`
- **Depends on**: T1
- **Blocks**: WS_03 (config loading and selectors)

## Goal & Why

- **Goal**: Selector rules, merge order, storage and secret handling in `docs/references/config.md`, plus JSON
  Schemas, examples and tests.
- **Why**: The format is a public contract. Changing it later breaks users.

## Subtask Progress Table

| # | Subtask | Status |
| --- | --- | --- |
| 1 | Selector semantics, override order, storage, secret references | ✅ Done |
| 2 | Global and RDS schemas | ✅ Done |
| 3 | Valid examples and invalid fixtures, with tests | ✅ Done (15 pass) |
| 4 | User reviews the format | ✅ Done, 2026-12-23 |

## Decisions Made (🔒 accepted by the user, 2026-12-23)

- **D1: conditions AND within an entry, entries OR, exclude wins.** _Rejected: a query language; powerful but
  harder to read and validate._
- **D2: thresholds in human units per alarm.** _Rejected: raw CloudWatch units, the cause of legacy bug L1._
- **D3: secrets by reference only.** _Rejected: inline secrets, which end up in git._
- **D4: files uploaded to S3 by the installer.** _Rejected: Parameter Store, whose size limits are tight for
  larger configs; and bundling in the function package, which needs a redeploy for each change._
- **D5: `custom_alarms` cover metrics we do not ship.** It keeps the vision's "which metrics and dimensions".
- **D7: overrides cover custom alarms too**, so one resource can differ in any alarm. _Rejected: built-in alarms
  only; found by the user's question about single resources._
- **D6: v1 covers several regions of one account.** Other accounts are added later without breaking the format.

## Known gaps

- `local_storage_free`, `storage_network_throughput` and `volume_free` need totals that the RDS API may not
  return. Check in phase 02 before promising percentages.
- `blocked_transactions` needs metric math.

## Success Criteria

| # | Criterion | Status |
| --- | --- | --- |
| SC-1 | Every example validates; every invalid file fails at the expected place | ✅ |
| SC-2 | The user accepts the format | ✅ |
