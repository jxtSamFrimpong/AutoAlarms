# EC2 Plan

> **Status**: Planned 2026-12-24. WS_13 and WS_14 are built; see [alarms_ec2.md](alarms_ec2.md). All questions are answered, at the end.

EC2 differs from the other services. AWS sees an instance from outside: CPU, network, status checks. Memory and disk
usage are only visible from inside, so something must run on the instance. This splits the work into two separate jobs:

| Job | What it does | Needs | Default |
| --- | --- | --- | --- |
| **Alarms** | Creates CloudWatch alarms, as for every service | Read access, as today | On when `ec2.yaml` is enabled |
| **Agents** | Installs and configures software on instances | Permission to run commands on instances | **Off** |

They only meet in CloudWatch: the alarm job uses whatever agent metrics exist and does not care who installed the agent.

## Alarms that need no agent

| Alarm | Metric | Default | Applies to | Source |
| --- | --- | --- | --- | --- |
| `cpu` | `CPUUtilization` | > 80%, 5 min x 3 | Every instance | AWS |
| `status_system` | `StatusCheckFailed_System` | failed, 5 min x 2 | Every instance | AWS, see below |
| `status_instance` | `StatusCheckFailed_Instance` | failed, 5 min x 2 | Every instance | AWS, see below |
| `status_disks` | `StatusCheckFailed_AttachedEBS` | failed, 1 min x 10 | Nitro instances | AWS |
| `status_performance` | `StatusCheckFailed_Performance` | failed, 5 min x 2 | GPU families that report it | Ours |
| `cpu_credits` | `CPUCreditBalance` | less than 10 minutes at full speed | Burstable instances in standard mode | Ours |

AWS recommends one alarm on the combined `StatusCheckFailed`. We split it with the same timing, because the response
differs: a system failure is AWS's to fix, or solved by moving the instance; an instance failure is the user's.

CPU arrives every 5 minutes unless the user pays for detailed monitoring, so a shorter period would have gaps.

## Alarms that use an agent's metrics

| Alarm | Linux metric | Windows metric | Proposed default (ours) |
| --- | --- | --- | --- |
| `memory` | `mem_used_percent` | `Memory % Committed Bytes In Use` | > 80%, 5 min x 3 |
| `disk_used` | `disk_used_percent`, per mount | `LogicalDisk % Free Space`, per drive | > 80%, warning at 70% |
| `disk_inodes` | `disk_inodes_free` / `disk_inodes_total` | none | < 10% free |
| `swap` | `swap_used_percent` | `Paging File % Usage` | > 50% |
| `agent_silent` (moved to WS_15) | Memory metric stopped arriving | same | 15 minutes while the instance runs |

AWS publishes no recommended numbers for these. Processes, GPUs and anything else the agent can collect go through
`custom_alarms`.

- **Found, not assumed.** An alarm must name a metric's exact dimensions, and those depend on the agent's config.
  We ask CloudWatch which metrics each instance sends and alarm on those. This also supports agents the user installed.
- **New instances take a while.** CloudWatch may need 15 minutes to list a new metric, so the job checks again later.
- **One disk alarm per real disk.** Temporary and read-only file systems, such as `tmpfs` and `squashfs`, are left out.
- **`agent_silent`** only exists once an instance has sent metrics. Without it, a dead agent looks like a healthy disk.

## Configuration: one file, with a way out

`ec2.yaml` stays the only file most users write. AutoAlarms turns it into the CloudWatch agent's JSON and stores that in
Parameter Store, because that is where the agent's installer reads it. **Parameter Store is delivery, not something users edit.**

```yaml
version: 1
enabled: true

alarms:
  memory: { threshold: 85 }

agents:                      # leave this out and nothing is installed
  cloudwatch:
    enabled: true
    collect: [memory, disk, swap]
    interval: 60             # seconds
  datadog:
    enabled: true
    site: datadoghq.eu
    api_key: { secret: "observability/datadog" }   # the name of a secret, never the key
    select:
      include: [{ tags: { env: [prod] } }]
  tools: [ncdu]
```

**Which agent is the default is up to the user.** An enabled agent without `select` goes on every covered instance, including
new ones; with `select`, only on those that match. Several can be on at once.

| The user wants | They write |
| --- | --- |
| Sensible defaults | `collect` and `interval`, as above |
| Full control of the agent | `config: { file: cloudwatch-agent.json }`, their own JSON, next to `ec2.yaml` |
| To keep a config they already have | `config: { parameter: /my/existing/parameter }`, which we read and never write |
| To install agents themselves | No `agents` section; the alarms still work |

Every agent has its own `select`, with the same rules as alarms. A Parameter Store value holds 4 KB, or 8 KB when paid for;
a longer config is refused when the file is read, not on the instance.

**The interval is a cost choice.** Agent metrics are custom metrics, billed per metric, per instance and per disk. The
default is 60 seconds. An alarm's period is never shorter than the interval, or it would see gaps.

## How agents are installed

1. An instance starts, or its tags or the config change. The job is queued as usual.
2. Not reachable through Systems Manager (SSM) yet? Check again later. Still not after the last check: report it.
3. Read the operating system, version and chip type from SSM, not from the instance's name or image.
4. Pick the installer. An unsupported combination is reported and skipped, never tried.
5. Run **our own SSM document**, which installs, writes the config, starts the agent and checks that it runs.
6. A fingerprint of agent, version and config goes with the command. If the last success has the same one, do nothing.

The scripts must be safe to run twice, since SSM only keeps command history for 30 days.

| Option | For | Against |
| --- | --- | --- |
| **Commands sent by AutoAlarms** (lean) | Same selection rules, exclusions, reports and rechecks as alarms | We handle retries |
| SSM State Manager associations | AWS repeats them, and covers new instances | Tag targets must **all** match and cannot exclude, so `select` would not work |
| Build into the machine image | Fastest start | The user's pipeline, not ours. Works already, as we use what we find |

**Safety**, because this runs as administrator on every selected machine:

- Off by default, twice: in `ec2.yaml`, and in a Terraform switch, `install_agents`, that grants the permission.
- **The first alone is a preview**: AutoAlarms reports what it would install and where, and installs nothing.
- The permission covers our own documents only, not `AWS-RunShellScript`, so it cannot run arbitrary commands.
- Versions are pinned and downloads verified. No piping an unpinned script from the internet into a shell.
- Rolled out in small batches, stopping when several fail.
- **API keys never appear in a command**, since commands are kept in history. The instance fetches the key itself.
- We never change the user's instance roles or security groups. If one lacks a permission, we report which.
- Switching an agent off stops us managing it. Uninstalling needs an explicit `state: absent`.

## Naming: one instance, one identity

The original tool set Datadog's `hostname` to the instance's Name tag. Two instances named `web` became one host.

**Rule: the identity is always the instance ID. The name is only a label.** Names repeat and change; instance IDs do not.

| Agent | Identity | Name shown to people |
| --- | --- | --- |
| CloudWatch | `InstanceId` dimension | Alarm title |
| Datadog | Instance ID, never the Name tag | `name` tag |
| New Relic | Instance ID, which it already prefers on AWS | `display_name`, as `web (i-0abc...)` |
| OpenTelemetry (OpenObserve and others) | `host.id` | `host.name` |
| Prometheus | Instance ID label from EC2 discovery | `name` label |
| Simple Observability | To be checked | To be checked |

Every agent also gets `account`, `region`, and the tags the user lists. The installer replaces a hostname that was baked
into a machine image, or copies of that image would merge again. A test installs two instances with the same name.

## Which agents

| Group | Agents | Notes |
| --- | --- | --- |
| **1. CloudWatch** | CloudWatch agent | The only one that feeds our alarms |
| **2. Own agent** | Datadog, New Relic, Simple Observability | Each has its own installer and key |
| **3. OpenTelemetry collector** | OpenObserve, and any other service that accepts OpenTelemetry | One integration, many destinations |
| **4. Prometheus** | `node_exporter`, `windows_exporter` | Prometheus fetches from the instance, so the user must open the port to it |

Each is one small adapter that answers: which systems it supports, how to install it, its config, how to check it. Adding
another must not touch the engine. We install and configure these agents. Their alarms and dashboards stay in their own
products; AutoAlarms only creates CloudWatch alarms.

**`ncdu`** is a disk usage viewer, not an agent. It is installed from the system's own packages where they have it, and
reported as unavailable elsewhere. `tools` is a fixed list, not a way to install any package.

## Operating systems and chips

| System | x86 | ARM (Graviton) | Notes |
| --- | --- | --- | --- |
| Amazon Linux 2 and 2023 | yes | yes | |
| Ubuntu | 22.04 and later | 22.04 | AWS lists newer versions for x86 only |
| Debian, RHEL, SUSE | yes | yes | Exact versions per agent |
| Rocky, AlmaLinux, Oracle Linux | yes | not listed | CloudWatch agent |
| Windows Server | 2016 and later | not applicable | Different metric names and installer |
| macOS | yes | yes | Later, if someone asks |
| Bottlerocket | no | no | Installs nothing; alarms without an agent still work |

This is the CloudWatch agent's list, read 2026-12-24. The others get their own when we build them. Kubernetes (EKS) nodes are
skipped for installs by default, because AWS wants the agent there installed as an EKS add-on.

## Auto scaling groups

Groups replace instances all the time. With alarms per instance, every replacement creates a set and leaves one behind,
and in report mode, our default, those are never removed. Proposal:

- Instances in a group get **no alarms of their own** by default. The **group** does: average CPU, and fewer instances in
  service than wanted.
- `include_group_members: true` brings back alarms per instance.
- Agents are still installed on group members when selected.

Stopped instances keep their alarms, which stay quiet. Terminated instances' alarms are obsolete, as for any resource.

## Workstreams

| Workstream | What | Runs commands on instances |
| --- | --- | --- |
| WS_13 | EC2 and auto scaling group alarms: CPU, status checks, credits | No |
| WS_14 | Memory, disk and swap alarms from agents that are already there, Linux and Windows | No |
| WS_15 | Install engine, CloudWatch agent, `tools` | Yes |
| WS_16 | Datadog and New Relic | Yes |
| WS_17 | OpenTelemetry collector with OpenObserve, then Prometheus exporters and Simple Observability | Yes |

WS_13 and WS_14 are useful alone and need no new kind of permission. **WS_15 should wait for the first real deployment**:
moto records commands but does not run them. Scripts can be tested in Linux containers for both chip types; Windows and SSM
itself need real instances.

## To check before building

- How each vendor's agent behaves when its host name is baked into an image, and on Windows
- Whether AutoAlarms or the instance's own role should read the API key, and what each vendor's installer accepts
- Which distributions package `ncdu`, and for which chips; Amazon Linux needs a closer look
- Simple Observability: identity, supported systems, whether its installer can be pinned
- Whether auto scaling group metrics must be switched on by the user first

## Questions, answered by the user

1. ~~**EC2-Q1**: Auto scaling groups: alarms on the group instead of each instance?~~ **Yes** (user, 2026-12-24). Users can
   turn on alarms per instance; those of deleted instances are then reported or deleted, depending on the mode.
2. ~~**EC2-Q2**: Installing agents: off by default, with its own Terraform switch?~~ **Yes** (user, 2026-12-24), and users
   choose which agents are on. This narrows D-DEFAULT-ON to alarms. Switching off does not uninstall; `state: absent` does.
3. ~~**EC2-Q3**: `ec2.yaml` as the only file, with own JSON or an existing parameter as the way out?~~ **Yes** (user,
   2026-12-24).
4. ~~**EC2-Q4**: Order of agents: CloudWatch, Datadog, New Relic, OpenObserve, Prometheus, Simple Observability?~~ **Yes**
   (user, 2026-12-24).
5. ~~**EC2-Q5**: Is "simple observability" the product at simpleobservability.com?~~ **Yes** (user, 2026-12-24).

## Sources

[Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html) ·
[status checks](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-system-instance-status-check.html) ·
[agent metrics](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/metrics-collected-by-CloudWatch-agent.html) ·
[agent systems](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/supported-operating-systems.html) ·
[association targets](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-state-manager-targets-and-rate-controls.html) ·
[ListMetrics](https://docs.aws.amazon.com/AmazonCloudWatch/latest/APIReference/API_ListMetrics.html) ·
[Datadog host names](https://docs.datadoghq.com/agent/faq/how-datadog-agent-determines-the-hostname/) ·
[New Relic host names](https://docs.newrelic.com/docs/infrastructure/infrastructure-troubleshooting/troubleshoot-infrastructure/host-name-changes/)
(vendor pages seen through search results only)
