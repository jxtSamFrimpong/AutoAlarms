"""What EC2 knows about the machines behind managed services."""

import re
from dataclasses import dataclass

from botocore.exceptions import ClientError

from autoalarms.core.models import Target
from autoalarms.providers.aws.clients import Clients


@dataclass(frozen=True)
class Capacity:
    memory_bytes: float
    vcpus: int
    network_bytes: float | None
    """Bytes per second it can sustain."""
    nitro: bool = False


class Hardware:
    """Looks up instance types and remembers them."""

    def __init__(self, clients: Clients) -> None:
        self._clients = clients
        self._known: dict[tuple[Target, str], Capacity | None] = {}

    def capacity(self, target: Target, instance_class: str) -> Capacity | None:
        """``instance_class`` is written as in RDS or ElastiCache. None if EC2 has no such type."""
        key = (target, instance_class)
        if key not in self._known:
            self._known[key] = self._look_up(target, instance_class)
        return self._known[key]

    def _look_up(self, target: Target, instance_class: str) -> Capacity | None:
        # Some Oracle classes add options, as in db.r5.4xlarge.tpc2.mem2x: twice the memory.
        _, family, size, *options = instance_class.split(".")
        extra = next((int(o[3:-1]) for o in options if re.fullmatch(r"mem\dx", o)), 1)
        try:
            [found] = self._clients.get("ec2", target).describe_instance_types(
                InstanceTypes=[f"{family}.{size}"]
            )["InstanceTypes"]
        except ClientError as error:
            if error.response["Error"]["Code"] == "InvalidInstanceType":
                return None
            raise
        cards = found.get("NetworkInfo", {}).get("NetworkCards", ())
        gigabits = sum(c.get("BaselineBandwidthInGbps", 0) for c in cards)
        return Capacity(
            memory_bytes=found["MemoryInfo"]["SizeInMiB"] * 1024**2 * extra,
            vcpus=found["VCpuInfo"]["DefaultVCpus"],
            network_bytes=gigabits * 1e9 / 8 or None,
            nitro=found.get("Hypervisor") == "nitro",
        )
