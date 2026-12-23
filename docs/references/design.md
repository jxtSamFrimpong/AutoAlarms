# Design

> **Status**: Proposed 2026-12-23. Becomes binding when WS_01 locks it. Items marked **OD-n** are open
> decisions tracked in `.claude/CLAUDE.md`.

## One operation

Create, update, refresh, delete and cleanup are the same operation at different scopes: compare the
alarms that should exist with those that do, then fix the difference.

```
cloud event ──┐
weekly timer ─┼─> queue ─> reconcile(scope) ─> create / update / delete
config change ┘
alarm fires ─> notifier ─> Teams / Slack / Discord / Telegram
```

| Trigger                                        | Scope                              |
| ---------------------------------------------- | ---------------------------------- |
| Resource created, changed, retagged or deleted | That resource                      |
| Weekly timer                                   | Everything, including orphans      |
| Config changed                                 | Every resource the change affects  |

The queue absorbs bursts, retries failures, and delays a recheck when a resource is not ready yet.

## Invariants

1. **Every trigger reconciles.** No separate create, delete or refresh logic.
2. **Idempotent.** A second identical run makes zero write calls.
3. **Own what we touch.** Alarms carry an ownership tag; anything else is left alone. A tag on a resource
   opts it out.
4. **Never delete on doubt.** If a listing fails or is incomplete, skip deletions. One run may delete
   only up to a configured cap.
5. **Stable identity.** Names derive from cloud, service, resource and rule, never the threshold.
6. **Cloud-free core.** `core/` imports no cloud SDK; providers implement its interface.
7. **Sourced defaults.** Every default threshold links to provider documentation.

## Structure

```
src/autoalarms/
  core/        reconcile, config, selectors, models
  notify/      teams, slack, discord, telegram
  providers/
    aws/       events, cloudwatch, services/{rds,msk,...}
    gcp/ azure/      (later)
deploy/aws/terraform/
config/examples/   tests/{unit,contract,e2e}/
```

A service plugin answers three questions: which resources exist, which events matter, and which alarms
are recommended. GCP and Azure stay undesigned until AWS works; do not generalise early.

## Configuration

One global file plus one per service, validated against a schema before deployment. Illustrative:

```yaml
# msk.yaml
enabled: true
select:
  include:
    - tags: { env: [prod, staging] }
    - name: "payments-*"
  exclude:
    - tags: { autoalarms: ["off"] }
alarms:
  cpu: { threshold: 70 }
  heap_memory: { enabled: false }
overrides:
  - match: { name: "payments-*" }
    alarms: { disk: { threshold: 75 } }
notify: { critical: [telegram, teams], warning: [slack] }
```

An `include` matches if any entry matches; within an entry, all conditions must match. `exclude` wins.
To settle in WS_01: override precedence, where the file is stored, and how secrets are referenced.

## Dry run

Shows planned changes and an estimated alarm cost without writing anything.

## Open decisions

| ID   | Question                                  | Lean                                         | Alternative                                    |
| ---- | ----------------------------------------- | -------------------------------------------- | ---------------------------------------------- |
| OD-1 | First service?                            | RDS (hardest, so it tests the design)        | ElastiCache or MSK (simpler)                   |
| OD-2 | Which resources are covered by default?   | All of an enabled service, with exclusions   | Opt in by tag: cheaper, easy to forget         |
| OD-3 | Someone hand-edits one of our alarms?     | Overwrite it                                 | Detect and leave it, risking drift             |
| OD-4 | Provider gives no number for a metric?    | Off until the user sets one                  | Ship our own number, clearly labelled          |
| OD-5 | Accounts and regions in v1?               | One of each per deployment                   | Multi-account from the start                   |
| OD-6 | Tools and licence?                        | Python, Terraform, Apache-2.0                | MIT; other languages                           |

## Known facts and unknowns

| Topic | What we know | Confidence |
| --- | --- | --- |
| Updating an alarm | `PutMetricAlarm` replaces the whole configuration and ignores tags on existing alarms | AWS SDK docs |
| Reading ownership | `DescribeAlarms` does not return tags | AWS SDK model |
| Finding owned alarms | The Resource Groups Tagging API lists CloudWatch alarms as supported | Search summary; **test it** |
| Tag permission | Creating an alarm with tags needs `cloudwatch:TagResource` | AWS SDK docs |
| MSK readiness | A [re:Post answer](https://repost.aws/questions/QUYfv35JbUQiOXT2sBLyMKVQ/eventbridge-event-patterns-for-msk-and-eks) says no state-change event is emitted | May be outdated; **test it** |
| Recommended alarms | AWS publishes [a list](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html), plus pages for [MSK](https://docs.aws.amazon.com/msk/latest/developerguide/bestpractices-cw-alarms.html) and [OpenSearch](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/cloudwatch-alarms.html) | Pages not yet read in full |
| Cost | About $0.10 per standard alarm metric per month in US East | Third-party sources; check [pricing](https://aws.amazon.com/cloudwatch/pricing/) |

Similar tool: [amazon-cloudwatch-auto-alarms](https://github.com/aws-samples/amazon-cloudwatch-auto-alarms)
(EC2, RDS, Lambda; configured by tags and environment variables; MIT-0).
