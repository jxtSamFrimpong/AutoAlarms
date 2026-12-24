# Workstream WS_13: EC2 Alarms Without an Agent

## Workstream Overview

- **Parent Phase**: [03 More AWS Services](../phases/03_more_services.md)
- **Status**: ✅ Completed 2026-12-24
- **Dependencies**: WS_12. Plan: [ec2_plan.md](../references/ec2_plan.md)

## Goals & Deliverables

- [x] [Alarms](../references/alarms_ec2.md) for instances and auto scaling groups
- [x] Events, permissions, schema, example and documentation
- [x] Resources can have a label: shown to people and matched by `name`, but never part of an alarm's identity

## Locked Decisions

- **WS13-D1: group members get no alarms of their own unless `include_group_members` is on** (user, 2026-12-24).
  _Rejected: alarms per instance by default, which leaves a set behind at every replacement._
- **WS13-D2: alarms of deleted instances follow the general rule**: reported, or deleted in delete mode (user, 2026-12-24).
- **WS13-D3: an instance that is shutting down is already gone.** There is no way back from that state.
- **WS13-D4: instances are checked one at a time**, unlike MSK and the services after it, because accounts can have
  thousands and their events name the instance.

## Fixed on the way

Checking one resource alone could treat the alarms of another as obsolete, if its name was the first one's plus a slash
(`shop` and `shop/web`). Group names may contain slashes.

## Known gaps

- Changes to groups, and to an instance's credit mode, depend on CloudTrail or the weekly refresh.
- AWS sends a tag event per instance, so retagging thousands at once makes that many jobs.
