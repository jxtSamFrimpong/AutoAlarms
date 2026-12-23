# AutoAlarms Docs & Planning Hub

Planning and context for a project built over many sessions. Architecture lives in
**`references/design.md`**; current working state lives in **`../.claude/CLAUDE.md`**.

## The planning hierarchy

| Tier           | Horizon | Lives in                | Answers                                                        |
| -------------- | ------- | ----------------------- | -------------------------------------------------------------- |
| **Phase**      | ~1 week | `phases/NN_*.md`        | What does this stretch of work achieve?                        |
| **Workstream** | ~1 day  | `workstreams/wsNN_*.md` | What gets delivered, with which locked decisions and criteria? |
| **Task**       | ~1 hour | `active/TASK_*.md`      | What exactly is built, tested and expected to fail?            |
| **Subtask**    | minutes | inside a task tracker   | One checkable step                                             |

Horizons describe scope, not deadlines.

## Lifecycle

```
Phase plan → workstream spec → task made implementation-ready (decisions, assumptions, tests, criteria)
  → implement and update the progress table → review and sign-off → /house-keeping archives it
```

Write detail just in time: only the current phase has workstream specs, and only the current
workstream has task trackers.

## Directory map

```
docs/
├── phases/        Phase plans + TEMPLATE.md
├── workstreams/   Workstream specs + TEMPLATE.md + deferments.md
├── active/        Live task trackers + TEMPLATE.md
├── archive/       decisions.md, tasks/, plans/
└── references/    vision.md, design.md, legacy.md, config.md, alarms_<service>.md
```

## Conventions

- **Names**: phases `NN_name.md`, workstreams `wsNN_name.md`, tasks `TASK_WS<NN>_T<n>.md`.
- **Status icons**: `✅ Completed` · `🔄 In Progress` · `⬚ Not started` · `❌ Blocked`.
- **Decisions** record choice, rationale and rejected alternative (protocol in `../.claude/CLAUDE.md`).
- **"Not now" decisions** go in `workstreams/deferments.md` with a trigger for revisiting them.
- **Prove assumptions first.** An unproven cloud behaviour gets a spike before work depends on it.
- **This repo is public.** Nothing sensitive goes in these files.

## Roadmap

| Phase | Goal                                                              | Status      |
| ----- | ----------------------------------------------------------------- | ----------- |
| 01    | [Foundation](phases/01_foundation.md): design, config, core engine | ✅          |
| 02    | [RDS end to end](phases/02_rds.md), with chat messages             | 🔄           |
| 03    | [More AWS services](phases/03_more_services.md): MSK, ElastiCache, OpenSearch, EC2 | 🔄 |
| 04    | Dashboards per kind of resource                                   | ⬚           |
| 05    | Hardening, docs and v1.0                                          | ⬚           |
| 06    | Second cloud (GCP or Azure)                                       | ⬚           |
