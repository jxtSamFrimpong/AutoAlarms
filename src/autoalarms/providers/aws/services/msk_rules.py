"""The built-in MSK alarms: what to watch, when it applies, and the default threshold.

The reasoning and sources are in docs/references/alarms_msk.md. Keep both in step.
"""

from dataclasses import dataclass

from autoalarms.providers.aws.services.definitions import AWS, GUIDANCE, Definition, percent_of

_IAM_CONNECTIONS = 3000
"""MSK's default limit per broker. Users can raise it, but the API does not show that."""

_STANDARD_PARTITIONS = {"small": 300, "large": 1000, "xlarge": 1000, "2xlarge": 2000}
_STANDARD_LARGER = 4000
_EXPRESS_PARTITIONS = {
    **{"large": 1000, "xlarge": 1000, "2xlarge": 2500, "4xlarge": 6000},
    **{"8xlarge": 12000, "12xlarge": 16000, "16xlarge": 20000},
}


@dataclass(frozen=True)
class Facts:
    """What the rules need to know about a cluster or one of its brokers."""

    kind: str
    broker_type: str
    """``standard``, ``express`` or ``serverless``."""
    size: str = ""
    """Broker instance type, such as ``kafka.m7g.large``."""
    detailed: bool = False
    """True if the cluster publishes the metrics that need PER_BROKER monitoring."""
    iam: bool = False
    """True if clients can sign in with IAM."""

    @property
    def standard(self) -> bool:
        return self.broker_type == "standard"

    @property
    def burstable(self) -> bool:
        return ".t3." in self.size


def recommended_partitions(facts: Facts) -> float | None:
    """AWS's recommended partitions per broker, replicas included. None if the size is new to us."""
    size = facts.size.rsplit(".", 1)[-1]
    if facts.broker_type == "express":
        return _EXPRESS_PARTITIONS.get(size)
    if size in _STANDARD_PARTITIONS:
        return _STANDARD_PARTITIONS[size]
    return _STANDARD_LARGER if size.endswith("xlarge") else None


def _broker(f: Facts) -> bool:
    return f.kind == "broker"


def _standard_broker(f: Facts) -> bool:
    return _broker(f) and f.standard


_IAM = {"Client Authentication": "IAM"}

DEFINITIONS: tuple[Definition[Facts], ...] = (
    Definition(
        *("offline_partitions", "OfflinePartitionsCount", ">=", 1, 3, AWS),
        "Some partitions are unavailable.",
        applies=lambda f: f.kind == "cluster" and f.standard,
    ),
    Definition(
        *("cpu", "CpuUser", ">=", 60, 3, AWS),
        "The broker's CPU is busier than MSK recommends.",
        applies=_broker,
        period=300,
        expression="a + b",
        inputs={"a": "CpuUser", "b": "CpuSystem"},
    ),
    Definition(
        *("partitions", "PartitionCount", ">=", 100, 3, AWS),
        "The broker holds more partitions than AWS recommends for its size.",
        applies=_broker,
        scale=lambda f: percent_of(recommended_partitions(f)),
        period=300,
    ),
    Definition(
        *("under_min_isr", "UnderMinIsrPartitionCount", ">=", 1, 3, AWS),
        "Some partitions have too few in-sync replicas, so writes to them can fail.",
        applies=_standard_broker,
    ),
    Definition(
        *("disk_used", "KafkaDataLogsDiskUsed", ">=", 80, 3, AWS),
        "The broker's data disk is filling up.",
        applies=_standard_broker,
        period=300,
    ),
    Definition(
        *("heap_memory", "HeapMemoryAfterGC", ">=", 60, 3, AWS),
        "Kafka is using much of its memory even after cleaning up.",
        applies=_standard_broker,
        period=300,
    ),
    Definition(
        *("cpu_credits", "CPUCreditBalance", "<=", 100, 3, AWS),
        "The broker is running out of CPU credits and will slow down.",
        applies=lambda f: _standard_broker(f) and f.burstable,
        period=300,
    ),
    Definition(
        *("request_handler_idle", "RequestHandlerAvgIdlePercent", "<=", 30, 3, AWS),
        "The threads that serve requests are nearly all busy.",
        applies=lambda f: _standard_broker(f) and f.detailed,
        scale=lambda _: 0.01,
        period=300,
    ),
    Definition(
        *("network_processor_idle", "NetworkProcessorAvgIdlePercent", "<=", 30, 3, AWS),
        "The threads that handle network traffic are nearly all busy.",
        applies=lambda f: _standard_broker(f) and f.detailed,
        scale=lambda _: 0.01,
        period=300,
    ),
    Definition(
        *("file_descriptors", "KafkaFileDescriptorsUsagePercent", ">", 80, 3, AWS),
        "The broker is running out of file descriptors and may fail to restart.",
        applies=lambda f: _standard_broker(f) and f.detailed,
        period=300,
    ),
    Definition(
        *("memory_mapped_files", "KafkaMemoryMappedFilesUsagePercent", ">", 80, 3, AWS),
        "The broker is running out of memory-mapped files and may fail to restart.",
        applies=lambda f: _standard_broker(f) and f.detailed,
        period=300,
    ),
    Definition(
        *("iam_connections", "ClientConnectionCount", ">=", 80, 3, GUIDANCE),
        "The broker is close to its limit of IAM connections.",
        applies=lambda f: _broker(f) and f.iam,
        scale=lambda _: percent_of(_IAM_CONNECTIONS),
        statistic="Sum",
        dimensions=_IAM,
    ),
    Definition(
        *("iam_connection_rate", "ConnectionCreationRate", ">=", 80, 3, GUIDANCE),
        "Clients are opening IAM connections almost as fast as MSK allows.",
        applies=lambda f: _broker(f) and f.iam and f.detailed,
        scale=lambda f: percent_of(4 if f.burstable else 100),
        statistic="Sum",
    ),
)
BY_ID = {d.id: d for d in DEFINITIONS}
