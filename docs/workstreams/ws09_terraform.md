# Workstream WS_09: Terraform Module

## Workstream Overview

- **Parent Phase**: [02 RDS End to End](../phases/02_rds.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_07, WS_08

## Goals & Deliverables

- [x] `deploy/aws/terraform/`: function, queues, config bucket, event rules in every region, and permissions
- [x] `scripts/package.py`: a reproducible function package
- [x] `tests/deploy/`: deploys the module to a moto server, sends events and runs the packaged function
- [x] CI job `deploy`, and a release workflow that drafts a release when a `v*` tag is pushed
- [x] [Deployment guide](../deploy-aws.md) and an example

## Locked Decisions

- **WS09-D1: releases ship the module with the function inside.** Users need only Terraform. _Rejected: building the
  package during `apply`, which needs Python and pip on the user's machine._
- **WS09-D2: AWS provider 6.0 or newer.** One provider can manage many regions. _Rejected: a provider alias per region,
  which users would have to write themselves._
- **WS09-D3: Terraform reads regions, prefix, schedule and secret names from the config files.** One source of truth.
- **WS09-D4: IAM limits writes to alarms with our prefix.** Even a bug cannot touch other alarms.
- **WS09-D5: one message per invocation.** Otherwise a slow job could make finished ones run, and notify, twice.
- **WS09-D6: other regions forward events to the home event bus**, where the same rules match them again.

## What the emulator does differently

The deployment test works around these, each with a comment: moto takes messages for a connected function without
running it, matches every event to schedule-only rules, leaves out the `account` field, and reads two settings back
differently from how they were written.

## Known gaps

- Never applied to real AWS. Watch the first deployment for missing permissions and cross-region forwarding.
- A refused config is only visible in the log.
- The Terraform Registry needs a repository named `terraform-aws-<name>`. Until then, releases are a download.
