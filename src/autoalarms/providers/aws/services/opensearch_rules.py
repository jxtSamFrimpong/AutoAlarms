"""The built-in OpenSearch alarms: what to watch, when it applies, and the default threshold.

The reasoning and sources are in docs/references/alarms_opensearch.md. Keep both in step.
"""

from collections.abc import Callable
from dataclasses import dataclass

from autoalarms.providers.aws.services.definitions import AWS, OURS, Definition, percent_of

GIB = 1024**3
_LARGEST_HEAP_GIB = 32
_SHARDS_PER_HEAP_GIB = 25


@dataclass(frozen=True)
class Facts:
    """What the rules need to know about a domain. None means unknown."""

    data_nodes: int
    all_nodes: int
    """Data, dedicated master, warm and coordinator nodes together."""
    memory_bytes: float | None = None
    """Memory of one data node."""
    volume_gib: float | None = None
    """Disk of one data node, if it uses EBS."""
    masters: bool = False
    warm: bool = False
    cold: bool = False
    encrypted: bool = False

    @property
    def recommended_shards(self) -> float | None:
        if self.memory_bytes is None:
            return None
        heap = min(self.memory_bytes / GIB / 2, _LARGEST_HEAP_GIB)
        return _SHARDS_PER_HEAP_GIB * heap * self.data_nodes


def _always(_: Facts) -> bool:
    return True


def _peak(
    name: str,
    metric: str,
    threshold: float,
    points: int,
    summary: str,
    applies: Callable[[Facts], bool] = _always,
    period: int = 60,
) -> Definition[Facts]:
    """AWS's usual form: the highest value of any node reaches a limit."""
    return Definition(
        *(name, metric, ">=", threshold, points, AWS, summary),
        applies=applies,
        statistic="Maximum",
        period=period,
    )


def _masters(f: Facts) -> bool:
    return f.masters


def _warm(f: Facts) -> bool:
    return f.warm


def _cold(f: Facts) -> bool:
    return f.cold


def _encrypted(f: Facts) -> bool:
    return f.encrypted


_QUARTER_HOUR = 900

DEFINITIONS: tuple[Definition[Facts], ...] = (
    # Health
    _peak("status_red", "ClusterStatus.red", 1, 1, "Some data is unavailable."),
    _peak("status_yellow", "ClusterStatus.yellow", 1, 5, "Some data has no replica."),
    _peak(
        *("writes_blocked", "ClusterIndexWritesBlocked", 1, 1, "The domain refuses writes."),
        period=300,
    ),
    Definition(
        *("nodes", "Nodes", "<", 100, 3, OURS),
        "A node is missing.",
        applies=_always,
        scale=lambda f: percent_of(f.all_nodes),
        statistic="Minimum",
        period=300,
    ),
    _peak("snapshot_failed", "AutomatedSnapshotFailure", 1, 1, "An automatic snapshot failed."),
    # Storage
    Definition(
        *("storage_free", "FreeStorageSpace", "<=", 25, 1, AWS),
        "The fullest node is running out of disk.",
        applies=_always,
        scale=lambda f: percent_of(f.volume_gib and f.volume_gib * 1024),  # CloudWatch uses MiB
        statistic="Minimum",
    ),
    Definition(
        *("throughput_throttled", "ThroughputThrottle", ">=", 1, 1, OURS),
        "Disks have reached their throughput limit.",
        applies=lambda f: f.volume_gib is not None,
        statistic="Maximum",
        period=300,
    ),
    Definition(
        *("iops_throttled", "IopsThrottle", ">=", 1, 1, OURS),
        "Disks have reached their IOPS limit.",
        applies=lambda f: f.volume_gib is not None,
        statistic="Maximum",
        period=300,
    ),
    Definition(
        *("read_latency", "ReadLatency", ">=", 1000, 3, OURS),
        "Disk reads are very slow.",
        applies=lambda f: f.volume_gib is not None,
        scale=lambda _: 0.001,
    ),
    Definition(
        *("write_latency", "WriteLatency", ">=", 1000, 3, OURS),
        "Disk writes are very slow.",
        applies=lambda f: f.volume_gib is not None,
        scale=lambda _: 0.001,
    ),
    # Data nodes
    _peak(
        *("cpu", "CPUUtilization", 80, 3, "A data node has been busy for a long time."),
        period=_QUARTER_HOUR,
    ),
    _peak("jvm_memory", "JVMMemoryPressure", 95, 3, "A data node is almost out of memory."),
    _peak(
        *("old_gen_memory", "OldGenJVMMemoryPressure", 80, 3),
        "A data node holds on to much of its memory for long.",
    ),
    Definition(
        *("shards", "shards.active", ">=", 100, 1, AWS),
        "The domain has more shards than AWS recommends for its memory.",
        applies=_always,
        scale=lambda f: percent_of(f.recommended_shards),
        statistic="Maximum",
    ),
    # Requests
    Definition(
        *("server_errors", "5xx", ">=", 10, 5, AWS),
        "Many requests fail with a server error.",
        applies=_always,
        statistic="Sum",
        expression="IF(b > 0, 100 * a / b, 0)",
        inputs={"a": "5xx", "b": "OpenSearchRequests"},
    ),
    Definition(
        *("write_queue", "ThreadpoolWriteQueue", ">=", 100, 1, AWS),
        "Writes are waiting in line.",
        applies=_always,
    ),
    Definition(
        *("search_queue", "ThreadpoolSearchQueue", ">=", 500, 1, AWS),
        "Searches are waiting in line.",
        applies=_always,
    ),
    _peak(
        *("search_queue_peak", "ThreadpoolSearchQueue", 5000, 1),
        "A very large number of searches is waiting in line.",
    ),
    # These two metrics only ever count up, so watch the increase. See lesson in the catalogue.
    Definition(
        *("writes_rejected", "ThreadpoolWriteRejected", ">=", 1, 1, AWS),
        "Writes are being rejected.",
        applies=_always,
        statistic="Sum",
        expression="DIFF(a)",
        inputs={"a": "ThreadpoolWriteRejected"},
    ),
    Definition(
        *("searches_rejected", "ThreadpoolSearchRejected", ">=", 1, 1, AWS),
        "Searches are being rejected.",
        applies=_always,
        statistic="Sum",
        expression="DIFF(a)",
        inputs={"a": "ThreadpoolSearchRejected"},
    ),
    # Dedicated master nodes
    _peak(
        *("master_cpu", "MasterCPUUtilization", 50, 3, "A master node is too busy."),
        applies=_masters,
        period=_QUARTER_HOUR,
    ),
    _peak(
        *("master_jvm_memory", "MasterJVMMemoryPressure", 95, 3),
        "A master node is almost out of memory.",
        applies=_masters,
    ),
    _peak(
        *("master_old_gen_memory", "MasterOldGenJVMMemoryPressure", 80, 3),
        "A master node holds on to much of its memory for long.",
        applies=_masters,
    ),
    Definition(
        *("master_unreachable", "MasterReachableFromNode", "<", 1, 1, AWS),
        "The master node cannot be reached.",
        applies=_always,
        statistic="Maximum",
        period=300,
    ),
    # Encryption key
    _peak(
        *("key_disabled", "KMSKeyError", 1, 1, "The domain's encryption key is disabled."),
        applies=_encrypted,
    ),
    _peak(
        *("key_lost", "KMSKeyInaccessible", 1, 1),
        "The domain can no longer use its encryption key. Its data may be lost.",
        applies=_encrypted,
    ),
    # Warm and cold storage
    _peak(
        *("warm_cpu", "WarmCPUUtilization", 80, 3, "A warm node has been busy for a long time."),
        applies=_warm,
        period=_QUARTER_HOUR,
    ),
    _peak(
        *("warm_jvm_memory", "WarmJVMMemoryPressure", 95, 3),
        "A warm node is almost out of memory.",
        applies=_warm,
    ),
    _peak(
        *("warm_old_gen_memory", "WarmOldGenJVMMemoryPressure", 80, 3),
        "A warm node holds on to much of its memory for long.",
        applies=_warm,
    ),
    _peak(
        *("warm_queue", "HotToWarmMigrationQueueSize", 20, 3),
        "Many indexes are waiting to move to warm storage.",
        applies=_warm,
    ),
    _peak(
        *("warm_failed", "HotToWarmMigrationFailureCount", 1, 1),
        "An index could not be moved to warm storage.",
        applies=_warm,
    ),
    _peak(
        *("cold_queue", "WarmToColdMigrationQueueSize", 20, 3),
        "Many indexes are waiting to move to cold storage.",
        applies=_cold,
    ),
    _peak(
        *("cold_failed", "WarmToColdMigrationFailureCount", 1, 1),
        "An index could not be moved to cold storage.",
        applies=_cold,
    ),
)
