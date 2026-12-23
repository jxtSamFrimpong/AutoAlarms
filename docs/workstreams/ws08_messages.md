# Workstream WS_08: Messages

## Workstream Overview

- **Parent Phase**: [02 RDS End to End](../phases/02_rds.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_07

## Goals & Deliverables

- [x] `notify/`: Teams, Slack, Discord and Telegram. Discord and Telegram came forward from phase 03, because the
  config format already accepted them
- [x] Messages when an alarm fires and when it recovers
- [x] Reports about AutoAlarms' own work: obsolete and deleted alarms, and problems
- [x] Secrets read from Parameter Store or Secrets Manager

## Locked Decisions

- **WS08-D1: messages come from CloudWatch's state-change events, not alarm actions.** No SNS topic is needed in any
  region. _Rejected: SNS, one more thing to create per region._
- **WS08-D2: one queue message per channel.** A failing channel is retried without repeating the others.
- **WS08-D3: a refused webhook (such as 404) is logged, not retried.** Rate limits, server errors and connection
  failures are retried.
- **WS08-D4: no error may contain a webhook URL or token**, not even in a traceback.
- **WS08-D5: alarms muted in CloudWatch stay quiet.** So do recoveries that did not follow an alarm, and missing data.
- **WS08-D6: reports go to the `warning` channels** unless `notify.reports` names others, and only when there is
  something to say.

## For the Terraform module (WS_09)

- Forward `CloudWatch Alarm State Change` events for alarms that start with the prefix, from every region.
- Permissions: `ssm:GetParameter` and `secretsmanager:GetSecretValue`, for the referenced secrets only, plus
  `kms:Decrypt` if they use a customer key.
- The function needs a way out to the internet if it runs in a VPC.

## Known gaps

- The payloads follow each service's documented format, but nothing has been sent to a real channel yet.
- Delivery is at least once: a rare failure at the wrong moment can repeat a message.
- A message for an alarm still firing is sent once. There are no reminders.
