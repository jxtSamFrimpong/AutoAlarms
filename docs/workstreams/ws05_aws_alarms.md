# Workstream WS_05: CloudWatch Alarm Store

## Workstream Overview

- **Parent Phase**: [01 Foundation](../phases/01_foundation.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_04

## Goals & Deliverables

- [x] `providers/aws/clients.py`: every AWS client is tied to an account and region
- [x] `providers/aws/alarms.py`: list, create, update and delete alarms, with ownership tags
- [x] Tests on moto, including the engine and the store working together

Event handling moved to phase 02, where the RDS events give it something real to handle.

## Locked Decisions

- **WS05-D1: ownership and resource identity live in tags** (`autoalarms:managed`, `autoalarms:resource-kind`,
  `autoalarms:resource-name`, `autoalarms:severity`). _Rejected: parsing the alarm name, which breaks if a
  resource name contains a slash._
- **WS05-D2: never trust silence from the tag search.** New tags can take time to appear, so any alarm the search
  misses is asked directly.
- **WS05-D3: never set a unit, and treat one as a hand edit.** A wrong unit hides all data from the alarm (legacy
  bug L1).

## Permissions needed

`cloudwatch:DescribeAlarms`, `cloudwatch:PutMetricAlarm`, `cloudwatch:DeleteAlarms`,
`cloudwatch:ListTagsForResource`, `cloudwatch:TagResource`, `tag:GetResources`.

## Known gaps

- `AlarmSpec` holds a single metric. `blocked_transactions` (RDS) and CPU (MSK) need metric math.
- v1 refuses other accounts. Adding them means assuming a role in `clients.py`.
- Untested against real AWS: throttling limits, tag delay and the exact permissions.
