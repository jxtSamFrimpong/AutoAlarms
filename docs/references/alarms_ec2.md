# EC2 Alarm Catalogue

> **Status**: Built 2026-12-24, for alarms that need nothing installed. Memory and disk come later; see
> [ec2_plan.md](ec2_plan.md). AWS facts were read the same day.

Sources: [recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html) ·
[status checks](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-system-instance-status-check.html) ·
[EC2 metrics](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/viewing_metrics_with_cloudwatch.html) ·
[group metrics](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-metrics.html)

| Alarm | Metric | Fires at | Period | Applies to | Source |
| --- | --- | --- | --- | --- | --- |
| `cpu` | `CPUUtilization` | > 80% | 5 min x 3 | Instances, and the average of a group | AWS for instances, ours for groups |
| `status_system` | `StatusCheckFailed_System` | failed | 5 min x 2 | Instances | AWS guidance |
| `status_instance` | `StatusCheckFailed_Instance` | failed | 5 min x 2 | Instances | AWS guidance |
| `status_disks` | `StatusCheckFailed_AttachedEBS` | failed | 1 min x 10 | Nitro instances, except bare metal | AWS |
| `status_performance` | `StatusCheckFailed_Performance` | failed | 5 min x 2 | P5, P5e, P5en, P6-B200, P6-B300 | Ours |
| `cpu_credits` | `CPUCreditBalance` | < 10 minutes at full speed | 5 min x 3 | T instances with standard credits | Ours |
| `group_capacity` | `GroupInServiceCapacity` below `GroupDesiredCapacity` | yes | 1 min x 10 | Groups that publish both | AWS |

## Good to know

- **Status checks are split.** AWS recommends one alarm on `StatusCheckFailed`. A system failure is solved by moving the
  instance, an instance failure inside it, so we use one alarm each with AWS's timing.
- **Credits**: one credit runs one vCPU at full speed for a minute. Instances in unlimited mode are billed instead of slowed
  down, so they get no alarm. A T3 in standard mode starts without credits and may alarm for its first hours.
- **`group_capacity` needs group metrics**, which are free but off by default. Switch them on for the group and the alarm
  appears. AutoAlarms does not change the group itself.
- **Stopped instances** keep their alarms, which have no data meanwhile. Terminated ones are treated as gone at once.
- **Names**: alarms are tied to the instance ID, so instances with the same Name tag stay apart. The name is shown in the
  message.
