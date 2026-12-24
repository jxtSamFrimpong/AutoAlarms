# CLAUDE.md — AutoAlarms Knowledge Base

> **Last Updated**: 2026-12-23
> **Status**: 🔄 **Phase 03: all five services have alarms (up to WS_14). Still waiting for the first real deployment, by the user.**

---

## What This Project Is

**AutoAlarms** is an event-driven observability utility that anyone can plug into their cloud account.
It creates, updates, refreshes and deletes alarms (and later dashboards) as resources come and go.
AWS first, then GCP and Azure.

- **`docs/references/vision.md`**: what we are building and why.
- **`docs/references/design.md`**: architecture, the **source of truth**. Read it before any design choice.
- **`docs/references/config.md`**: the configuration format users write.
- **`docs/references/alarms_rds.md`** **`alarms_msk.md`**, **`alarms_elasticache.md`** **`alarms_opensearch.md`** and
  **`alarms_ec2.md`**: metrics, thresholds, sources and caveats.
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
make test-deploy   # about two minutes; needs Terraform. Deploys the module to an emulated AWS
```

Every task must pass `make check` before sign-off, with no test-count regression. CI runs the same.
Run
`make test-deploy` too when the module, the worker or the package changes.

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

- **Phase 01 (WS_01 to WS_05)**: config format, config engine, reconcile engine and CloudWatch alarm store, all
  tested without an AWS account.
- **Phase 02 (WS_06 to WS_09)**: RDS end to end, with chat messages and a Terraform module. Not yet run on real AWS.
- **WS_10 and WS_11**: MSK and ElastiCache. Changes in progress are checked again until they finish.
- **WS_12**: OpenSearch.
- **WS_13**: EC2 instances and auto scaling groups, with nothing installed.
- **WS_14**: EC2 memory, disk and swap alarms from agents already there.

**What is being worked on**:

- Nothing in progress. The plan for the rest of EC2 is `docs/references/ec2_plan.md`.

**Active task trackers**:

- None

**What is next**:

1. First real deployment, by the user, following "First look" in `docs/deploy-aws.md`. Fix what it reveals, then close phase 02.
2. WS_15: installing the CloudWatch agent, after the first real deployment and as planned in `docs/references/ec2_plan.md`.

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
  alarms alone [DECIDED, user].** This includes the alarms of a resource that was just deleted. _Rejected: deleting
  by default, and an exception for confirmed deletions._

- **D-EC2-GROUPS: an auto scaling group gets alarms instead of its instances [DECIDED, user, 2026-12-24].** Users can turn
  on alarms per instance. _Rejected: per instance by default._

- **D-AGENTS: nothing is installed on instances until the user enables an agent in `ec2.yaml` and sets `install_agents` in
  Terraform [DECIDED, user, 2026-12-24].** Users choose which agents, and where. Switching one off does not uninstall it.
  _Rejected: a default agent for everyone._

**Open decisions for user**:

- None
