# CLAUDE.md — AutoAlarms Knowledge Base

> **Last Updated**: 2026-12-23
> **Status**: 🟡 **Design proposed, awaiting decisions OD-1 to OD-6. No product code on `main` yet.**

---

## What This Project Is

**AutoAlarms** is an event-driven observability utility that anyone can plug into their cloud account.
It creates, updates, refreshes and deletes alarms (and later dashboards) as resources come and go.
AWS first, then GCP and Azure.

- **`docs/references/vision.md`**: what we are building and why.
- **`docs/references/design.md`**: architecture, the **source of truth**. Read it before any design choice.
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

Every task must pass this before sign-off. _Proposed; WS_02 makes it real._

`pytest` green · `ruff check` and `ruff format --check` clean · `mypy` clean ·
`terraform fmt -check` and `terraform validate` clean · no test-count regression.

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
7. Every default threshold links to its source.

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

- **Reset**: old code preserved on `dev/legacy` and `dev/company-neutral`; `main` cleared.
- **Design**: vision captured and architecture proposed in `docs/references/`.
- **Harness**: this planning structure, hooks and the `/house-keeping` skill, ported from Quotagate.

**What is being worked on**:

- Nothing in progress. Waiting on the open decisions below.

**Active task trackers**:

- None

**What is next**:

1. User settles OD-1 to OD-6.
2. WS_01: lock the design and write the config schema (`docs/workstreams/ws01_design_and_config.md`).
3. WS_02: bootstrap the Python project, green gate and CI.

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

**Open decisions for user** (all block WS_01; details in `design.md`):

- **OD-1 First service.** Lean: RDS, then MSK.
- **OD-2 Coverage default.** Lean: every matching resource of an enabled service, with exclusions.
  Alternative: opt in by tag.
- **OD-3 Hand-edited alarms.** Lean: overwrite; config is the source of truth.
- **OD-4 No recommended number from the provider.** Lean: alarm stays off until the user sets one.
- **OD-5 Accounts and regions.** Lean: one account and region per deployment for v1.
- **OD-6 Tools and licence.** Lean: Python, Terraform, Apache-2.0.
