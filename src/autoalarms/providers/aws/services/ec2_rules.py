"""The built-in EC2 alarms that need nothing installed on the instance.

The reasoning and sources are in docs/references/alarms_ec2.md. Keep both in step.
"""

from dataclasses import dataclass

from autoalarms.providers.aws.services.definitions import AWS, GUIDANCE, OURS, Definition


@dataclass(frozen=True)
class Facts:
    """What the rules need to know about an instance or an auto scaling group."""

    kind: str
    """``instance`` or ``group``."""
    vcpus: int | None = None
    nitro: bool = False
    gpu_checks: bool = False
    """The instance family reports performance status checks."""
    limited_credits: bool = False
    """Burstable, and slowed down when its CPU credits run out."""
    counts_instances: bool = False
    """The group publishes how many instances it has and wants."""


def _instance(f: Facts) -> bool:
    return f.kind == "instance"


DEFINITIONS: tuple[Definition[Facts], ...] = (
    Definition(
        *("cpu", "CPUUtilization", ">", 80, 3, AWS),
        "The CPU has been busy for 15 minutes.",
        applies=lambda _: True,
        special=lambda f: (80, OURS) if f.kind == "group" else None,
        period=300,  # What EC2 sends unless the user pays for detailed monitoring.
    ),
    Definition(
        *("status_system", "StatusCheckFailed_System", ">=", 1, 2, GUIDANCE),
        "The hardware or network under the instance has a problem. Stopping and starting it moves "
        "it to other hardware.",
        applies=_instance,
        statistic="Maximum",
        period=300,
    ),
    Definition(
        *("status_instance", "StatusCheckFailed_Instance", ">=", 1, 2, GUIDANCE),
        "The instance's operating system or network does not respond.",
        applies=_instance,
        statistic="Maximum",
        period=300,
    ),
    Definition(
        *("status_disks", "StatusCheckFailed_AttachedEBS", ">=", 1, 10, AWS),
        "An attached EBS disk does not respond.",
        applies=lambda f: _instance(f) and f.nitro,
        statistic="Maximum",
    ),
    Definition(
        *("status_performance", "StatusCheckFailed_Performance", ">=", 1, 2, OURS),
        "A hardware fault is slowing the instance's accelerators.",
        applies=lambda f: _instance(f) and f.gpu_checks,
        statistic="Maximum",
        period=300,
    ),
    Definition(
        *("cpu_credits", "CPUCreditBalance", "<", 10, 3, OURS),
        "The instance is running out of CPU credits and will be slowed down.",
        applies=lambda f: _instance(f) and f.limited_credits,
        scale=lambda f: f.vcpus,  # One credit runs one vCPU at full speed for a minute.
        statistic="Minimum",
        period=300,
    ),
    Definition(
        *("group_capacity", "GroupInServiceCapacity", ">=", 1, 10, AWS),
        "The group has had less capacity than it wants for 10 minutes.",
        applies=lambda f: f.kind == "group" and f.counts_instances,
        expression="IF(a < b, 1, 0)",
        inputs={"a": "GroupInServiceCapacity", "b": "GroupDesiredCapacity"},
    ),
)
