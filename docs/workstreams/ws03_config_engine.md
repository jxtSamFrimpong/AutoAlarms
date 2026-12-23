# Workstream WS_03: Config Engine

## Workstream Overview

- **Parent Phase**: [01 Foundation](../phases/01_foundation.md)
- **Status**: ✅ Completed 2026-12-23
- **Dependencies**: WS_01, WS_02

## Goals & Deliverables

- [x] `core/models.py`: resources, rules and alarm settings, each tied to an account and region
- [x] `core/config.py`: loads files, reports every problem at once with file and field
- [x] `core/selectors.py`: include, exclude, opt-out tag and patterns
- [x] `core/settings.py`: merges defaults, service settings and overrides for one resource
- [x] A test that `core/` imports no cloud SDK (invariant 6)

## Locked Decisions

- **WS03-D1: error messages never repeat a rejected value.** It may be a pasted webhook or token. _Rejected:
  echoing it for convenience._
- **WS03-D2: repeated YAML keys are errors.** YAML silently keeps the last one. _Rejected: default behaviour._
- **WS03-D3: configuration is parsed from text, not paths**, so local folders and S3 use the same code.

## Cross-Task Contracts

- `alarms_for(config, resource, rules)` returns the alarms a resource **should** have. WS_04 compares them with
  what exists.
- A provider supplies the `Rule`s that apply to a resource, with engine-specific defaults already chosen, and
  normalises attributes: `sqlserver-se` must arrive as `sqlserver`.
- `alarms_for` raises `ConfigError` for contradictory settings on one resource. WS_04 must keep that resource's
  existing alarms and carry on with the others.
