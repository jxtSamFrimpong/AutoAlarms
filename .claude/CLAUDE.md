# CLAUDE.md — AutoAlarms Knowledge Base

> **Last Updated**: 2026-12-23
> **Status**: 🔄 **Phase 01: reconcile engine done (WS_04). Next: the AWS provider base (WS_05).**

---

## What This Project Is

**AutoAlarms** is an event-driven observability utility that anyone can plug into their cloud account.
It creates, updates, refreshes and deletes alarms (and later dashboards) as resources come and go.
AWS first, then GCP and Azure.

- **`docs/references/vision.md`**: what we are building and why.
- **`docs/references/design.md`**: architecture, the **source of truth**. Read it before any design choice.
- **`docs/references/config.md`**: the configuration format users write.
- **`docs/references/alarms_rds.md`**: RDS metrics, thresholds, sources and engine caveats.
- **`docs/references/legacy.md`**: what the old code did, and the bugs we must not repeat.
- **`docs/README.md`**: how planning works here (phase → workstream → task).

This file is the _working state_. When it disagrees with `design.md` on architecture, `design.md` wins.

## Branches

| Branch                | Purpose                                                                         |
| --------------------- | ------------------------------------------------------------------------------- |
| `main`                | The new open-source project                                                     |
| `dev/legacy`          | Scrubbed snapshot of the original code. Reference only                          |
| `dev/company-neutral` | Original modules without company ties. Reference for porting; **do not merge** (`main` deleted those files, so a merge would drop or conflict) |

## Green Gate

```bash
make setup   # once per clone, inside a virtualenv; also enables the pre-push secret scan
make check   # the gate: ruff, mypy strict, pytest
make fix     # formatting and safe lint fixes
```

Every task must pass `make check` before sign-off, with no test-count regression. CI runs the same.
Terraform checks join when the module exists.

---

## Conventions

### Engineering integrity

- **A product, not a prototype.** Shortcuts need a written reason and a plan to remove them.
- **Fix root causes at the right layer.** If a fix feels like a workaround, stop and diagnose.
- **Tests prove the production path.** A test that mocks away the broken part is a deferred bug.
- **The gate is a ratchet.** Never loosen assertions or skip tests to make it pass.

### Invariants (full text in `design.md`)

1. Every trigger runs the same operation: reconcile a scope.
2. Running twice changes nothing the second time.
3. Only touch alarms we own.
4. Never delete when a listing failed or was incomplete.
5. Alarm identity never contains a threshold.
6. `core/` imports no cloud SDK.
7. Every default threshold links to its source, or is labelled as an AutoAlarms value.
8. Every resource, alarm and event carries its account and region.

### This repo is public

Never commit secrets, webhook URLs, account IDs or private company details, including in `docs/`.
Enable the secret scan once per clone: `git config core.hooksPath .githooks` (needs `gitleaks`).

---

## Agent Roles

- **`principal-architect`**: plans, diagnoses, reviews and signs off. Does not write code.
- **`backend-systems-engineer`**: implements, tests and keeps the task tracker current. Does not
  write Review Notes or Sign-off.

These agents are defined in the user's own Claude setup, not in this repo. Where they are missing, one
session does both jobs but keeps the steps separate. Spawn agents only when the user asks.

---

## Decision Log Protocol

A **decision** is a deliberate, durable choice between alternatives that constrains future work. Do
not log routine implementation details, TODOs or status.

- **Open**: needs the user. Lives under **Open decisions for user** with options, a lean, and what it
  blocks. A recommendation is not a decision until the user accepts it.
- **Resolved**: a dated block with **choice, rationale and rejected alternative**.

Keep at most **2** dated Resolved blocks here. `/house-keeping` moves older ones to
`docs/archive/decisions.md`, oldest first. Hooks only remind; they never edit files.

---

## Session State

### Current Session (2026-12-23)

**What was completed**:

- **Reset, harness and design**: old code on `dev/legacy` and `dev/company-neutral`; design locked.
- **WS_01 to WS_03**: RDS catalogue and config format locked; project and CI set up; config loading, resource matching and final alarm settings.
- **WS_04**: reconcile engine with report and delete modes, on `dev/ws04-reconcile`.

**What is being worked on**:

- Nothing in progress.

**Active task trackers**:

- None

**What is next**:

1. WS_05: AWS provider base (alarms, tags, events), tested with moto.
2. Phase 02: the RDS plugin.

**Resolved decisions**:

**Decisions resolved (2026-12-23)**:

- **D-NEUTRAL: no company ties in any module [DECIDED, user].** AutoAlarms is for everyone's use.
  _Rejected: keep the original company-shaped modules._
- **D-RESET: `main` starts empty; old code is reference only [DECIDED, user].** _Rejected: refactor the
  old modules in place._
- **D-CONFIG: users configure through a file per kind of resource [DECIDED, user]**, choosing resources
  by tag, label or name pattern, and which metrics to alarm on. Thresholds default to the cloud
  provider's recommendations.
- **D-CHANNELS: shared modules for Teams, Discord, Slack and Telegram [DECIDED, user].**

- **D-FIRST: RDS is the first service [DECIDED, user].** Its engine differences make it the best test of the
  design. _Rejected: a simpler service first._
- **D-DEFAULT-ON: an enabled service covers every matching resource [DECIDED, user]**, with exclusions.
  _Rejected: opt in by tag._
- **D-THRESHOLD: where the provider gives no number, use a field-tested or agreed value [DECIDED, user]**,
  labelled as ours. _Rejected: leave the alarm off._
- **D-DRIFT: the weekly refresh overwrites hand edits [DECIDED, user].** _Rejected: leave them alone._
- **D-REACH: one deployment eventually covers all configured accounts and regions; v1 covers one account
  [DECIDED, user].** _Rejected: a deployment per account and region._
- **D-PYTHON: the engine is written in Python [DECIDED, user].**

- **D-INSTALL: users deploy through a Terraform module [DECIDED, user].** The engine stays independent of it.
  _Rejected: a Terraform provider (Go plugin, no benefit) and a custom CLI._
- **D-LICENCE: Apache-2.0 [DECIDED, user].**
- **D-RDS-VALUES: AWS's numbers by default, with optional warnings [DECIDED, user].** Two deliberate
  differences: free memory 10% (AWS suggests 25%) and PostgreSQL replica lag 300 s (AWS says 60 s).

- **D-CONFIG-FORMAT: the format in `docs/references/config.md` [DECIDED, user].** Details and rejected
  alternatives are in `docs/archive/tasks/TASK_WS01_T3.md`.

- **D-NO-AWS: development and CI use no AWS account [DECIDED, user].** moto emulates AWS; see "Testing without a
  cloud account" in `design.md`. _Rejected: LocalStack, which since 2026 reportedly needs an account and token
  even for free use, a hurdle for contributors._

- **D-OBSOLETE: obsolete alarms are reported by default and deleted only in delete mode; skip rules leave chosen
  alarms alone [DECIDED, user].** _Rejected: deleting by default._

**Open decisions for user**:

- **OD-8 Deletion events in report mode.** When a resource is deleted, its alarms are currently only reported
  unless delete mode is on. Alternative: always delete on a confirmed deletion event, and let the mode govern
  only the sweep for leftovers. Blocks nothing; one small change.
