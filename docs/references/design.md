# Design

> **Status**: 🔒 Locked 2026-12-23. Changing it needs a logged decision.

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
   opts it out, and `reconcile.skip` leaves chosen alarms alone.
4. **Never delete on doubt.** Obsolete alarms are only reported unless the user turns deletion on. If a
   listing fails or is incomplete, nothing counts as obsolete. Above a configured cap, nothing is deleted.
5. **Stable identity.** An alarm is identified by its account, region and name. The name holds the prefix,
   service, resource and rule, never the threshold.
6. **Cloud-free core.** `core/` imports no cloud SDK; providers implement its interface.
7. **Sourced defaults.** Every default threshold links to provider documentation, or is labelled as ours.
8. **Targeted.** Every resource, alarm and event carries its account and region.

## Structure

```
src/autoalarms/
  core/        reconcile, config, selectors, models
  notify/      messages and the channels that carry them
  providers/
    aws/       events, cloudwatch, services/{rds,msk,...}
    gcp/ azure/      (later)
deploy/aws/terraform/
config/examples/   tests/{unit,contract,e2e}/
```

A service plugin answers three questions: which resources exist, which events matter, and which alarms
are recommended. GCP and Azure stay undesigned until AWS works; do not generalise early.

## Reach: one deployment, eyes everywhere

One deployment watches the events of every configured account and region, and manages the alarms there.
Alarms are bound to their resource, so each one lives **in the same account and region as its resource**.
(CloudWatch requires this for regions: an alarm
[cannot watch another region's metric](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Cross-Account-Cross-Region.html).)

```
        hub (one account, one region)
        engine · queue · notifier · config
          ▲ events            │ assumes a role
          │                   ▼
   each target account + region
   event forwarding rule · role · the alarms themselves
```

- **Events** reach the hub through EventBridge, which can forward across accounts and regions.
- **Notifications** use the same path: CloudWatch publishes alarm state changes to EventBridge, so targets
  should need no SNS topics.
- **Targets** need only a small footprint: a forwarding rule per region and one role per account.

**v1 covers one account.** To keep the door open, every resource, alarm and event carries a target
(account and region) from the first commit, and cloud clients are only obtained through that target.

## Threshold sources

In order: the provider's published number, then the provider's guidance (a formula or range), then an
AutoAlarms value from field use, clearly labelled. The user's config overrides all three. The first
catalogue is [alarms_rds.md](alarms_rds.md).

## Service rules

A service declares its alarms as data: metric, unit, threshold and the **conditions** under which the rule
applies (engine, role, level, features). RDS needs this most and drives the design.

## Deployment

Users deploy AutoAlarms with a **Terraform module**. The engine is Python and knows nothing about Terraform;
the module creates the function, queue, event rules and permissions, and uploads the config. It is a module,
not a provider: nothing here needs a new Terraform resource type.

| Option | For | Against |
| --- | --- | --- |
| **Terraform module** (chosen) | Widely used, works on all three clouds, already proven with the original tool | User needs Terraform |
| CloudFormation | One click, no tools; StackSets can roll the target footprint out to many accounts | AWS only |
| Own CLI | Nicest experience | We would maintain an installer |

Being on the Terraform Registry is a distribution bonus, not the reason. CloudFormation is a good later
addition for multi-account targets.

## Configuration

One global file plus one per service, checked against published schemas. See [config.md](config.md).

## Testing without a cloud account

Development and CI use no AWS account. Three layers:

1. **Pure tests** for the core, with an in-memory provider that can misbehave on demand: failed or partial
   listings, throttling, tags that show up late.
2. **[moto](https://github.com/getmoto/moto)** for the AWS provider: a free, in-process AWS emulator. A trial on
   2026-12-23 covered tagged and p90 alarms, tag search, RDS engines, Aurora members, separate regions, and
   EventBridge to SQS.
3. **Recorded events**: samples from AWS's documentation, checked against our event parsing.

**What emulators cannot prove**: delays, quotas, exact permissions, and which events AWS really sends. moto also
differs in one place we found: updating an alarm changes its tags, which real AWS does not. So the engine must
not depend on tags appearing quickly, and the first real deployment is treated as a test.

## Dry run

Shows planned changes and an estimated alarm cost without writing anything.

## Decisions

Settled and open decisions are in `.claude/CLAUDE.md`.

## Known facts and unknowns

| Topic | What we know | Confidence |
| --- | --- | --- |
| Updating an alarm | `PutMetricAlarm` replaces the whole configuration and ignores tags on existing alarms | AWS SDK docs |
| Reading ownership | `DescribeAlarms` does not return tags | AWS SDK model |
| Finding owned alarms | The [Resource Groups Tagging API](https://docs.aws.amazon.com/resourcegroupstagging/latest/APIReference/Welcome.html) supports CloudWatch alarms; how fast new tags appear is unknown | AWS docs; **test the delay** |
| Tag permission | Creating an alarm with tags needs `cloudwatch:TagResource` | AWS SDK docs |
| MSK readiness | A [re:Post answer](https://repost.aws/questions/QUYfv35JbUQiOXT2sBLyMKVQ/eventbridge-event-patterns-for-msk-and-eks) says no state-change event is emitted | May be outdated; **test it** |
| Recommended alarms | AWS's [list](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html) covers RDS, ElastiCache and EC2, not MSK or OpenSearch, which have [their](https://docs.aws.amazon.com/msk/latest/developerguide/bestpractices-cw-alarms.html) [own pages](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/cloudwatch-alarms.html) | AWS docs |
| Hand edits | CloudWatch [publishes an event](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/cloudwatch-and-eventbridge.html) when an alarm's configuration changes | AWS docs |
| Cost | About $0.10 per standard alarm metric per month in US East | Third-party sources; check [pricing](https://aws.amazon.com/cloudwatch/pricing/) |

Similar tool: [amazon-cloudwatch-auto-alarms](https://github.com/aws-samples/amazon-cloudwatch-auto-alarms)
(EC2, RDS, Lambda; configured by tags and environment variables; MIT-0).
