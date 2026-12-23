# Workstream WS_02: Project Bootstrap

## Workstream Overview

- **Parent Phase**: [01 Foundation](../phases/01_foundation.md)
- **Status**: 🔄 In Progress (waiting for the first green CI run)
- **Dependencies**: WS_01

## Goals & Deliverables

- [x] Installable package with the config schemas inside it (`pyproject.toml`)
- [x] One command for the green gate, `make check`: ruff, mypy strict, pytest
- [ ] CI runs the same gate on Python 3.12 and 3.13, builds the package and scans for secrets
- [x] Secret scan catches Teams and Discord webhooks, which gitleaks misses by default
- [x] `CONTRIBUTING.md`

## Locked Decisions

- **WS02-D1: Python 3.12 or newer.** The original tool ran on the Lambda 3.12 runtime. _Rejected: older
  versions, for no known user._
- **WS02-D2: pip, hatchling and a Makefile.** Contributors need nothing beyond Python. _Rejected: uv or
  Poetry, an extra tool for little gain at this size._
- **WS02-D3: warnings fail the tests.** _Rejected: ignoring them until they become breakage._
- **WS02-D4: CI actions are pinned to commit hashes.** _Rejected: tags, which can be moved._

## Notes

- boto3 is added with the AWS provider (WS_05), as an optional extra, so the core stays cloud-free.
- Terraform checks join the gate when the module exists (phase 02).
- CI scans the files as they are. The pre-push hook scans the commits being pushed.
