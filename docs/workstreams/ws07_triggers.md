# Workstream WS_07: Triggers

## Workstream Overview

- **Parent Phase**: [02 RDS End to End](../phases/02_rds.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_06

## Goals & Deliverables

- [x] `core/jobs.py`: units of work that travel through the queue
- [x] `providers/aws/events.py`: AWS events to jobs
- [x] `providers/aws/worker.py`: the Lambda function
- [x] Tests that run the whole function in moto: queue in, CloudWatch alarms out

## How it flows

```
EventBridge ─> queue ─> worker ─┬─ an event: put its jobs on the queue
                 ▲              └─ a job: reconcile, then queue any follow-up
                 └──────────────────┘
```

| Event | Jobs |
| --- | --- |
| RDS says a create, delete, resize or parameter change has finished | That database, then the rest of its Aurora cluster |
| Tags changed on a database | The same |
| Weekly schedule | Every service in every configured region |
| Config file uploaded or deleted | The same |

## Locked Decisions

- **WS07-D1: events only say where to look.** The comparison decides what to do, so late, repeated or mistaken events
  are harmless. _Rejected: acting on the event type._
- **WS07-D2: events become separate jobs.** One failing region or database is retried alone.
- **WS07-D3: only failures that may pass are retried.** Contradictory settings or a deletion cap would fail the same
  way again, so they are only reported.
- **WS07-D4: a refused config changes nothing and is not retried.** Uploading a corrected file triggers a refresh.
- **WS07-D5: a database that is not ready is checked again** after 1, 2, 4 and 8 minutes, then every 15, for just
  over two hours. After that, the weekly refresh finds it.
- **WS07-D6: accept tag changes in both forms**, as tag events and through CloudTrail, since the tag event is not clearly
  documented for RDS.

## For the Terraform module (WS_09)

- **Environment**: `AUTOALARMS_QUEUE_URL`, `AUTOALARMS_CONFIG_BUCKET`, optional `AUTOALARMS_CONFIG_PREFIX` (ending in `/`)
  and `AUTOALARMS_LOG_LEVEL`.
- **Handler**: `autoalarms.providers.aws.worker.handler`, with partial batch responses switched on.
- **Queue**: visibility timeout at least six times the function timeout, and a dead letter queue.
- **Other regions**: each needs a rule that forwards events to the home region.
- **Extra permissions**: `sqs:SendMessage`, `sqs:ReceiveMessage`, `sqs:DeleteMessage`, `sqs:GetQueueAttributes`,
  `s3:ListBucket`, `s3:GetObject`.

## Known gaps

- Removing a region from the config leaves its alarms behind, because nothing looks there any more. Exclude
  the region in delete mode first, as `config.md` explains.
- Aurora failover and database renames are picked up by the weekly refresh, not immediately.
