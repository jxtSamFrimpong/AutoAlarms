# Workstream WS_14: EC2 Memory, Disk and Swap Alarms

## Workstream Overview

- **Parent Phase**: [03 More AWS Services](../phases/03_more_services.md)
- **Status**: ✅ Completed 2026-12-24
- **Dependencies**: WS_13. Plan: [ec2_plan.md](../references/ec2_plan.md)

## Goals & Deliverables

- [x] [Alarms](../references/alarms_ec2.md) on what the CloudWatch agent sends, for Linux and Windows
- [x] Custom alarms on any other metric with an instance ID, through `namespace`
- [x] Chat messages show an instance's name next to its ID, also when an alarm recovers

## Locked Decisions

- **WS14-D1: ask CloudWatch which metrics exist, and never guess dimensions.** Works for agents we did not install.
  _Rejected: assuming AWS's default agent config._
- **WS14-D2: a rule can have one alarm per part of a resource.** A disk belongs to its instance, so its alarms go when the
  instance does. _Rejected: disks as resources of their own, whose alarms would outlive a terminated instance until the
  weekly refresh._
- **WS14-D3: if a disk was seen under two device names, use the one still sending.**

## Known gaps

- **No alarm yet when an agent stops sending.** The alarms then have no data and stay silent. A simple version would fire for
  every stopped instance, so it needs a formula that also checks the instance runs. Planned with WS_15.
- After a restart that renames a disk, both names count as sending for three hours, so the alarm may watch the old one
  until the next check. Leaving the device out of the agent's config (`drop_device`) avoids this.
- Agents without an instance ID in their metrics are not found.
- One disk cannot be given its own threshold; `reconcile.skip` can leave it out.
