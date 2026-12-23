# Vision

_From the project owner, 2026-12-23, lightly edited._

AutoAlarms is an **event-driven observability utility that anyone can plug into their cloud platform**.
It starts with AWS, then GCP and Azure. It covers alarms for resources, dashboards for kinds of
resources, and more over time.

## What it does

| When                    | Then                                                                 |
| ----------------------- | -------------------------------------------------------------------- |
| A resource is created   | Its associated alarms are created (e.g. a new MSK cluster)           |
| A resource changes      | Its alarms are updated to reflect the change                         |
| Once a week             | All alarms are refreshed so none goes stale                          |
| A resource is deleted   | Its alarms are reported as obsolete, or deleted if the user chose so |
| Cleanup runs            | The same, for every alarm whose resource no longer exists            |

## What it must be

- **Well tested** and **mostly idempotent**.
- **Sensible by default**: thresholds follow the cloud provider's own recommendations, or a
  field-tested value where the provider gives none.
- **Configurable by file**, per kind of resource: which resources to monitor (all, or a subset chosen by
  tags, labels and name patterns) and for which metrics and dimensions.
- **One deployment, eyes everywhere**: a single deployment eventually covers every configured account and
  region. v1 starts with one account.
- **Shared notification channels**: MS Teams, Discord, Slack and Telegram.
- **Truly open source**: no ties to any company.
