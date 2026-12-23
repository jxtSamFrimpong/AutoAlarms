"""The built-in RDS alarms: what to watch, when it applies, and the default threshold.

The reasoning and sources are in docs/references/alarms_rds.md. Keep both in step.
"""

from dataclasses import dataclass

from autoalarms.providers.aws.services.definitions import (
    AWS,
    GUIDANCE,
    OURS,
    Definition,
    percent_of,
)

GIB = 1024**3
TIB = 1024**4

AURORA = {"aurora-mysql", "aurora-postgresql"}
POSTGRES = {"postgres", "aurora-postgresql"}


@dataclass(frozen=True)
class Facts:
    """What the rules need to know about a database or cluster. None means unknown."""

    kind: str
    engine: str
    serverless: bool = False
    replica: bool = False
    has_readers: bool = False
    insights: bool = False
    storage_can_grow: bool = False
    storage_bytes: float | None = None
    memory_bytes: float | None = None
    vcpus: float | None = None
    network_bytes: float | None = None
    """Bytes per second the instance, or a cluster's writer, can sustain."""
    max_connections: float | None = None

    @property
    def aurora(self) -> bool:
        return self.engine in AURORA


def _instance(f: Facts) -> bool:
    return f.kind == "instance"


def _aurora_instance(f: Facts) -> bool:
    return _instance(f) and f.aurora


def _aurora_cluster(f: Facts) -> bool:
    return f.kind == "cluster" and f.aurora


_WRITER = {"Role": "WRITER"}

DEFINITIONS: tuple[Definition[Facts], ...] = (
    Definition(
        *("cpu", "CPUUtilization", ">", 90, 5, AWS),
        "CPU has been busy for several minutes.",
        applies=_instance,
        warning=80,
    ),
    Definition(
        *("connections", "DatabaseConnections", ">", 90, 5, GUIDANCE),
        "The database is close to refusing new connections.",
        applies=_instance,
        scale=lambda f: percent_of(f.max_connections),
    ),
    Definition(
        *("memory_free", "FreeableMemory", "<", 10, 15, OURS),
        "Little memory is left.",
        applies=_instance,
        scale=lambda f: percent_of(f.memory_bytes),
        special=lambda f: (5, GUIDANCE) if f.aurora else None,
    ),
    Definition(
        *("read_latency", "ReadLatency", ">", 20, 5, GUIDANCE),
        "Disk reads are slow.",
        applies=_instance,
        scale=lambda _: 0.001,
        statistic="p90",
    ),
    Definition(
        *("write_latency", "WriteLatency", ">", 20, 5, GUIDANCE),
        "Disk writes are slow.",
        applies=_instance,
        scale=lambda _: 0.001,
        statistic="p90",
    ),
    Definition(
        *("ebs_byte_balance", "EBSByteBalance%", "<", 10, 3, AWS),
        "Disk throughput credits are nearly used up.",
        applies=lambda f: _instance(f) and f.engine != "aurora-postgresql",
    ),
    Definition(
        *("ebs_io_balance", "EBSIOBalance%", "<", 10, 3, AWS),
        "Disk IOPS credits are nearly used up.",
        applies=lambda f: _instance(f) and not f.aurora,
    ),
    Definition(
        *("db_load", "DBLoad", ">", 100, 15, GUIDANCE),
        "More sessions are active than the CPUs can serve.",
        applies=lambda f: _instance(f) and f.insights and not f.serverless,
        scale=lambda f: percent_of(f.vcpus),
    ),
    Definition(
        *("storage_free", "FreeStorageSpace", "<", 10, 5, GUIDANCE),
        "The disk is nearly full.",
        # While RDS can still grow the disk by itself, AWS advises against this alarm.
        applies=lambda f: _instance(f) and not f.aurora and not f.storage_can_grow,
        scale=lambda f: percent_of(f.storage_bytes),
        statistic="Minimum",
    ),
    Definition(
        *("replica_lag", "ReplicaLag", ">", 60, 10, AWS),
        "This replica is behind its source.",
        applies=lambda f: _instance(f) and f.replica,
        special=lambda f: (300, OURS) if f.engine == "postgres" else None,
        statistic="Maximum",
    ),
    Definition(
        *("binlog_usage", "BinLogDiskUsage", ">", 80, 2, OURS),
        "Binary logs are filling the disk.",
        applies=lambda f: _instance(f) and f.engine in {"mysql", "mariadb"},
        scale=lambda f: percent_of(f.storage_bytes),
    ),
    Definition(
        *("transaction_ids", "MaximumUsedTransactionIDs", ">", 1_000_000_000, 1, AWS),
        "Transaction IDs are running out; vacuuming is not keeping up.",
        applies=lambda f: _instance(f) and f.engine in POSTGRES,
    ),
    Definition(
        *("replication_slot_lag", "OldestReplicationSlotLag", ">", 10, 1, OURS),
        "A replication slot is holding back a lot of log.",
        applies=lambda f: _instance(f) and f.engine in POSTGRES,
        scale=lambda _: GIB,
        statistic="Maximum",
    ),
    Definition(
        *("buffer_cache_hit", "BufferCacheHitRatio", "<", 80, 10, AWS),
        "Queries often have to read from disk.",
        applies=_aurora_instance,
    ),
    Definition(
        *("local_storage_free", "FreeLocalStorage", "<", 10, 5, GUIDANCE),
        "Temporary storage is nearly full.",
        applies=lambda f: _aurora_instance(f) and not f.serverless,
        # AWS lists local storage per class, at about twice the memory.
        scale=lambda f: percent_of(f.memory_bytes and f.memory_bytes * 2),
    ),
    Definition(
        *("undo_history_length", "RollbackSegmentHistoryListLength", ">", 1_000_000, 5, AWS),
        "Old row versions are piling up, usually behind a long transaction.",
        applies=lambda f: _instance(f) and f.engine == "aurora-mysql",
    ),
    Definition(
        *("blocked_transactions", "BlockedTransactions", ">", 5, 5, GUIDANCE),
        "Many transactions are waiting on locks.",
        applies=lambda f: _instance(f) and f.engine == "aurora-mysql",
        expression="IF(b > 0, 100 * a / b, 0)",
        inputs={"a": "BlockedTransactions", "b": "ActiveTransactions"},
    ),
    Definition(
        *("aurora_replica_lag", "AuroraReplicaLag", ">", 1000, 2, OURS),
        "This reader is behind the writer.",
        # Also on the writer, which has no data: roles swap in a failover, alarms should not.
        applies=lambda f: _aurora_instance(f) and f.has_readers,
    ),
    Definition(
        *("engine_uptime", "EngineUptime", "<=", 0, 2, AWS),
        "The writer is down.",
        applies=_aurora_cluster,
        dimensions=_WRITER,
    ),
    Definition(
        *("storage_network_throughput", "StorageNetworkThroughput", ">", 80, 5, GUIDANCE),
        "The writer is using most of its network bandwidth for storage.",
        applies=_aurora_cluster,
        scale=lambda f: percent_of(f.network_bytes),
        dimensions=_WRITER,
    ),
    Definition(
        *("volume_free", "AuroraVolumeBytesLeftTotal", "<", 10, 5, GUIDANCE),
        "The cluster volume is close to its size limit.",
        applies=lambda f: _aurora_cluster(f) and f.engine == "aurora-mysql",
        scale=lambda _: percent_of(128 * TIB),
    ),
    Definition(
        *("binlog_replication_error", "AuroraBinlogReplicaLag", "<=", -1, 2, AWS),
        "Replication from another cluster has failed.",
        applies=lambda f: _aurora_cluster(f) and f.engine == "aurora-mysql",
        dimensions=_WRITER,
    ),
)
BY_ID = {d.id: d for d in DEFINITIONS}
