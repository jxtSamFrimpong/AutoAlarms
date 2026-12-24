"""Alarms on what the CloudWatch agent sends from inside an instance.

An alarm must name a metric's exact dimensions, and those depend on how the agent is configured. So
we ask CloudWatch what each instance sends, whoever installed the agent, and never guess.
"""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

from autoalarms.core.models import Target
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.definitions import OURS, Definition

NAMESPACE = "CWAgent"
INSTANCE = "InstanceId"
_NOT_REAL_DISKS = {
    *("autofs", "cgroup", "devtmpfs", "efivarfs", "iso9660", "nsfs", "overlay", "proc"),
    *("ramfs", "squashfs", "sysfs", "tmpfs"),
}
_DRIVE = re.compile(r"[A-Z]:")

Dimensions = Mapping[str, str]
Sent = dict[str, list[tuple[str, Dimensions]]]
"""Metric names and dimensions, per instance."""


@dataclass(frozen=True)
class Found:
    """A metric that an instance really sends, or two of them in a formula."""

    rule_id: str
    dimensions: Dimensions
    metric: str
    part: str = ""
    """Which disk, if there can be several."""
    expression: str = ""
    inputs: Mapping[str, str] = field(default_factory=dict)


def _always(_: Found) -> bool:
    return True


DEFINITIONS: tuple[Definition[Found], ...] = (
    Definition(
        *("memory", "mem_used_percent", ">", 80, 3, OURS),
        "Memory is almost full.",
        applies=_always,
        period=300,
    ),
    Definition(
        *("swap", "swap_used_percent", ">", 50, 3, OURS),
        "The instance uses much of its swap space, which is slow.",
        applies=_always,
        period=300,
    ),
    Definition(
        *("disk_used", "disk_used_percent", ">", 80, 3, OURS),
        "The disk is filling up.",
        applies=_always,
        period=300,
        warning=70,
    ),
    Definition(
        *("disk_inodes", "disk_inodes_free", "<", 10, 3, OURS),
        "The disk can hold few more files, however much space is left.",
        applies=_always,
        period=300,
    ),
)
BY_ID = {d.id: d for d in DEFINITIONS}


def _windows(counter: str, name: str) -> tuple[str, str]:
    """AWS's documentation gives both spellings."""
    return f"{counter} {name}", name


_MEMORY = ("mem_used_percent", *_windows("Memory", "% Committed Bytes In Use"))
_SWAP = ("swap_used_percent", *_windows("Paging File", "% Usage"))
_DRIVE_FREE = _windows("LogicalDisk", "% Free Space")


class AgentMetrics:
    """Finds out what instances send. Remembers the answers, so use a new object per run."""

    def __init__(self, clients: Clients) -> None:
        self._clients = clients
        self._lists: dict[tuple[Target, str, str, str], Sent] = {}

    def of(self, target: Target, instance: str, alone: bool) -> list[Found]:
        """The metrics we have alarms for. ``alone`` saves work when no other instance matters."""

        def sent(*metrics: str) -> Iterator[tuple[str, Dimensions]]:
            for metric in metrics:
                for dimensions in self.series(target, NAMESPACE, metric, instance, alone):
                    yield metric, dimensions

        found: dict[tuple[str, str], Found] = {}

        def keep(item: Found) -> None:
            found.setdefault((item.rule_id, item.part), item)  # The best one comes first.

        for rule_id, metrics in (("memory", _MEMORY), ("swap", _SWAP)):
            for metric, dimensions in sent(*metrics):
                keep(Found(rule_id, dimensions, metric))
        for metric, dimensions in sent("disk_used_percent"):
            if part := _mount(dimensions):
                keep(Found("disk_used", dimensions, metric, part))
        for metric, dimensions in sent(*_DRIVE_FREE):
            drive = dimensions.get("instance", "")
            if _DRIVE.fullmatch(drive):
                used = {"expression": "100 - a", "inputs": {"a": metric}}
                keep(Found("disk_used", dimensions, metric, f"disk:{drive}", **used))  # type: ignore[arg-type]
        totals = [dimensions for _, dimensions in sent("disk_inodes_total")]
        for metric, dimensions in sent("disk_inodes_free"):
            if (part := _mount(dimensions)) and dimensions in totals:
                inputs = {"a": metric, "b": "disk_inodes_total"}
                keep(Found("disk_inodes", dimensions, metric, part, "100 * a / b", inputs))
        return list(found.values())

    def series(
        self, target: Target, namespace: str, metric: str, instance: str, alone: bool
    ) -> list[Dimensions]:
        """Every set of dimensions an instance sends a metric with, the best one first.

        Best is still arriving, as disks can get another device name at a restart, and then the
        fewest dimensions.
        """
        # One question about everything an instance sends, or one per metric about all instances.
        key = (target, namespace, "", instance) if alone else (target, namespace, metric, "")
        if key not in self._lists:
            self._lists[key] = self._ask(*key)
        listed = self._lists[key].get(instance, [])
        return [dimensions for name, dimensions in listed if name == metric]

    def _ask(self, target: Target, namespace: str, metric: str, instance: str) -> Sent:
        api = self._clients.get("cloudwatch", target)
        which = {"Name": INSTANCE, "Value": instance} if instance else {"Name": INSTANCE}
        question = {"Namespace": namespace, "Dimensions": [which]}
        if metric:
            question["MetricName"] = metric
        answers: Sent = {}
        # First what arrived in the last three hours, then in the last two weeks.
        for recent in ({"RecentlyActive": "PT3H"}, {}):
            listed = [
                (m["MetricName"], {d["Name"]: d["Value"] for d in m["Dimensions"]})
                for page in api.get_paginator("list_metrics").paginate(**question, **recent)
                for m in page["Metrics"]
            ]
            for name, dimensions in sorted(listed, key=lambda s: (len(s[1]), sorted(s[1].items()))):
                known = answers.setdefault(dimensions[INSTANCE], [])
                if (name, dimensions) not in known:
                    known.append((name, dimensions))
        return answers


def _mount(dimensions: Dimensions) -> str:
    path = dimensions.get("path", "")
    if not path or dimensions.get("fstype") in _NOT_REAL_DISKS or path.startswith("/snap/"):
        return ""
    return f"disk:{path}"
