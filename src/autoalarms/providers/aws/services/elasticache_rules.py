"""The built-in ElastiCache alarms: what to watch, when it applies, and the default threshold.

The reasoning and sources are in docs/references/alarms_elasticache.md. Keep both in step.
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


@dataclass(frozen=True)
class Facts:
    """What the rules need to know about a node or a serverless cache."""

    kind: str
    """``node`` or ``serverless``."""
    engine: str
    """``valkey``, ``redis`` or ``memcached``."""
    vcpus: int | None = None
    has_replicas: bool = False
    storage_limit_bytes: float | None = None
    """The most a serverless cache may store, if its owner set a limit."""

    @property
    def redis_like(self) -> bool:
        return self.engine in ("valkey", "redis")


def _node(f: Facts) -> bool:
    return f.kind == "node"


def _redis_node(f: Facts) -> bool:
    return _node(f) and f.redis_like


def _one_core(f: Facts) -> tuple[float, str] | None:
    """Valkey and Redis do most work on one core, so small nodes are full well below 90%."""
    if f.redis_like and f.vcpus and f.vcpus <= 2:
        return 90 / f.vcpus, GUIDANCE
    return None


DEFINITIONS: tuple[Definition[Facts], ...] = (
    Definition(
        *("cpu", "CPUUtilization", ">", 90, 5, GUIDANCE),
        "The node's CPU is close to its limit.",
        applies=_node,
        special=_one_core,
    ),
    Definition(
        *("engine_cpu", "EngineCPUUtilization", ">", 90, 5, AWS),
        "The core that runs the engine is close to its limit.",
        applies=lambda f: _redis_node(f) and (f.vcpus is None or f.vcpus > 2),
        warning=60,
    ),
    Definition(
        *("memory_used", "DatabaseMemoryUsagePercentage", ">", 70, 5, OURS),
        "The cache is filling up. When it is full, it evicts keys or refuses writes.",
        applies=_redis_node,
    ),
    Definition(
        *("memory_pressure", "SwapUsage", ">=", 1, 5, GUIDANCE),
        "The node is swapping more than the memory it has free.",
        applies=_redis_node,
        expression="IF(a > b, 1, 0)",
        inputs={"a": "SwapUsage", "b": "FreeableMemory"},
    ),
    Definition(
        *("evictions", "Evictions", ">=", 1, 1, OURS),
        "The cache is evicting keys to make room.",
        applies=_redis_node,
        statistic="Sum",
    ),
    Definition(
        *("connections", "CurrConnections", ">=", 1000, 10, OURS),
        "Many clients are connected.",
        applies=_redis_node,
    ),
    Definition(
        *("new_connections", "NewConnections", ">=", 50, 5, OURS),
        "Clients keep opening new connections instead of reusing them.",
        applies=_redis_node,
    ),
    Definition(
        *("replication_lag", "ReplicationLag", ">=", 50, 15, OURS),
        "This replica is behind its primary.",
        # On every node of a group with replicas: roles swap in a failover, alarms should not.
        applies=lambda f: _redis_node(f) and f.has_replicas,
        scale=lambda _: 0.001,
    ),
    Definition(
        *("traffic_managed", "TrafficManagementActive", ">=", 1, 15, GUIDANCE),
        "ElastiCache is holding back traffic because the node cannot keep up.",
        applies=_redis_node,
    ),
    Definition(
        *("throttled", "ThrottledCmds", ">=", 1, 5, OURS),
        "Requests are refused because load grows faster than the cache can scale.",
        applies=lambda f: f.kind == "serverless",
        statistic="Sum",
    ),
    Definition(
        *("storage_used", "BytesUsedForCache", ">=", 80, 5, OURS),
        "The cache is close to the storage limit you set.",
        applies=lambda f: f.kind == "serverless" and f.storage_limit_bytes is not None,
        scale=lambda f: percent_of(f.storage_limit_bytes),
    ),
)
BY_ID = {d.id: d for d in DEFINITIONS}
