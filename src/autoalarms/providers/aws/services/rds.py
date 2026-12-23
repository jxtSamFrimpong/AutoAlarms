"""Watch RDS and Aurora."""

import logging
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from botocore.exceptions import ClientError

from autoalarms.core.models import AlarmSettings, AlarmSpec, Resource, ResourceKey, Rule, Target
from autoalarms.core.ports import Listing, NotReady
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.rds_rules import BY_ID, DEFINITIONS, GIB, Facts

logger = logging.getLogger(__name__)

ENGINES = ("postgres", "mysql", "mariadb", "sqlserver", "oracle", "db2")
SERVERLESS = "db.serverless"
_CHANGING = {"creating", "deleting"}
_GONE = {
    *("DBInstanceNotFound", "DBInstanceNotFoundFault"),
    *("DBClusterNotFound", "DBClusterNotFoundFault"),
}
_CONNECTION_PARAMETER = {"oracle": "processes", "sqlserver": "user connections"}


@dataclass(frozen=True)
class Database(Resource):
    """An RDS instance or cluster, with the AWS descriptions it came from."""

    raw: Mapping[str, Any] = field(default_factory=dict)
    cluster: Mapping[str, Any] | None = None
    writer_class: str | None = None


@dataclass(frozen=True)
class Capacity:
    memory_bytes: float
    vcpus: int
    network_bytes: float | None


class Rds:
    """Implements the Service port. Use a new object per run: it remembers what it looks up."""

    name = "rds"

    def __init__(self, clients: Clients) -> None:
        self._clients = clients
        self._capacities: dict[tuple[Target, str], Capacity | None] = {}
        self._parameters: dict[tuple[Target, str], dict[str, str]] = {}
        self._facts: dict[tuple[Target, ResourceKey], Facts] = {}

    # Finding databases

    def list_resources(self, target: Target) -> Listing:
        rds = self._clients.get("rds", target)
        clusters = {
            c["DBClusterIdentifier"]: c
            for page in rds.get_paginator("describe_db_clusters").paginate()
            for c in page["DBClusters"]
        }
        instances = {
            i["DBInstanceIdentifier"]: i
            for page in rds.get_paginator("describe_db_instances").paginate()
            for i in page["DBInstances"]
        }
        found = [_instance(target, i, clusters) for i in instances.values()]
        found += [_cluster(target, c, instances) for c in clusters.values()]
        return Listing([d for d in found if d])

    def get_resource(self, target: Target, key: ResourceKey) -> Resource | None:
        if key.kind == "cluster":
            cluster = self._describe(target, "cluster", key.name)
            if cluster is None:
                return None
            writer = _writer(cluster)
            instance = self._describe(target, "instance", writer) if writer else None
            return _cluster(target, cluster, {writer: instance} if writer and instance else {})
        instance = self._describe(target, "instance", key.name)
        if instance is None:
            return None
        parent = instance.get("DBClusterIdentifier")
        cluster = self._describe(target, "cluster", parent) if parent else None
        return _instance(target, instance, {parent: cluster} if parent and cluster else {})

    def related(self, target: Target, key: ResourceKey) -> list[ResourceKey]:
        """Members of an Aurora cluster affect each other and the cluster."""
        cluster_name: str | None = key.name
        if key.kind == "instance":
            instance = self._describe(target, "instance", key.name)
            cluster_name = instance.get("DBClusterIdentifier") if instance else None
        cluster = self._describe(target, "cluster", cluster_name) if cluster_name else None
        if cluster is None:
            return []
        keys = [ResourceKey("cluster", cluster["DBClusterIdentifier"])]
        keys += [
            ResourceKey("instance", m["DBInstanceIdentifier"])
            for m in cluster.get("DBClusterMembers", ())
        ]
        return [k for k in keys if k != key]

    def _describe(self, target: Target, kind: str, name: str) -> dict[str, Any] | None:
        rds = self._clients.get("rds", target)
        try:
            if kind == "cluster":
                found = rds.describe_db_clusters(DBClusterIdentifier=name)["DBClusters"]
            else:
                found = rds.describe_db_instances(DBInstanceIdentifier=name)["DBInstances"]
        except ClientError as error:
            if error.response["Error"]["Code"] in _GONE:
                return None
            raise
        return dict(found[0])

    # Choosing alarms

    def rules(self, resource: Resource) -> list[Rule]:
        facts = self._facts_for(resource)
        rules = []
        for definition in DEFINITIONS:
            if not definition.applies(facts):
                continue
            if definition.scale(facts) is None:
                logger.warning("%s: no limit known, so no %s alarm", resource.name, definition.id)
                continue
            rules.append(
                Rule(
                    id=definition.id,
                    threshold=definition.default(facts)[0],
                    fires_when_low=definition.comparison.startswith("<"),
                    suggested_warning=definition.warning,
                    evaluation_periods=definition.points,
                    datapoints_to_alarm=definition.points,
                )
            )
        return rules

    def build(self, resource: Resource, settings: AlarmSettings, name: str) -> AlarmSpec:
        own = "DBClusterIdentifier" if resource.kind == "cluster" else "DBInstanceIdentifier"
        dimensions = {own: resource.name}
        if settings.custom:
            custom = settings.custom
            return AlarmSpec(
                name=name,
                resource=resource.key,
                metric=custom.metric,
                namespace="AWS/RDS",
                dimensions={**custom.dimensions, **dimensions},
                statistic=custom.statistic,
                comparison=custom.comparison,
                threshold=settings.threshold,
                period=settings.period,
                evaluation_periods=settings.evaluation_periods,
                datapoints_to_alarm=settings.datapoints_to_alarm,
                when_missing=custom.when_missing,
                severity=settings.severity,
                description=f"Custom alarm {settings.rule_id} on {resource.name}.",
            )
        definition = BY_ID[settings.rule_id]
        facts = self._facts_for(resource)
        default, source = definition.default(facts)
        origin = source if settings.threshold == default else "from your configuration"
        return AlarmSpec(
            name=name,
            resource=resource.key,
            metric=definition.metric,
            namespace="AWS/RDS",
            dimensions={**dimensions, **definition.dimensions},
            statistic=definition.statistic,
            comparison=definition.comparison,
            threshold=settings.threshold * (definition.scale(facts) or 1),
            period=settings.period,
            evaluation_periods=settings.evaluation_periods,
            datapoints_to_alarm=settings.datapoints_to_alarm,
            when_missing="missing",
            severity=settings.severity,
            description=f"{resource.name}: {definition.summary} Threshold: {origin}.",
            expression=definition.expression,
            inputs=definition.inputs,
        )

    # Working out limits

    def _facts_for(self, resource: Resource) -> Facts:
        assert isinstance(resource, Database)
        key = (resource.target, resource.key)
        if key not in self._facts:
            self._facts[key] = self._gather(resource)
        return self._facts[key]

    def _gather(self, db: Database) -> Facts:
        engine = db.attributes["engine"]
        if db.raw.get("Status" if db.kind == "cluster" else "DBInstanceStatus") in _CHANGING:
            raise NotReady
        if db.kind == "cluster":
            known = db.writer_class and db.writer_class != SERVERLESS
            writer = self._capacity(db.target, db.writer_class or "") if known else None
            return Facts("cluster", engine, network_bytes=writer.network_bytes if writer else None)

        raw, cluster = db.raw, db.cluster
        if raw.get("DBClusterIdentifier") and cluster is None:
            raise NotReady  # The cluster appeared or vanished while we were looking.
        serverless = raw["DBInstanceClass"] == SERVERLESS
        scaling = (cluster or {}).get("ServerlessV2ScalingConfiguration", {})
        capacity = None if serverless else self._capacity(db.target, raw["DBInstanceClass"])
        if serverless:
            memory = scaling["MaxCapacity"] * 2 * GIB if "MaxCapacity" in scaling else None
        else:
            memory = capacity.memory_bytes if capacity else None
        storage = raw.get("AllocatedStorage", 0)
        return Facts(
            kind="instance",
            engine=engine,
            serverless=serverless,
            replica=bool(raw.get("ReadReplicaSourceDBInstanceIdentifier")),
            has_readers=len((cluster or {}).get("DBClusterMembers", ())) > 1,
            insights=bool(raw.get("PerformanceInsightsEnabled")),
            storage_can_grow=(raw.get("MaxAllocatedStorage") or 0) > storage,
            storage_bytes=storage * GIB,
            memory_bytes=memory,
            vcpus=capacity.vcpus if capacity else None,
            max_connections=self._max_connections(db, memory, scaling.get("MinCapacity")),
        )

    def _capacity(self, target: Target, instance_class: str) -> Capacity | None:
        """Look the class up in EC2, which knows the hardware. None if EC2 has no such type."""
        key = (target, instance_class)
        if key not in self._capacities:
            # Some Oracle classes add options, as in db.r5.4xlarge.tpc2.mem2x: twice the memory.
            family, size, *options = instance_class.removeprefix("db.").split(".")
            extra = next((int(o[3:-1]) for o in options if re.fullmatch(r"mem\dx", o)), 1)
            try:
                [found] = self._clients.get("ec2", target).describe_instance_types(
                    InstanceTypes=[f"{family}.{size}"]
                )["InstanceTypes"]
            except ClientError as error:
                if error.response["Error"]["Code"] != "InvalidInstanceType":
                    raise
                self._capacities[key] = None
            else:
                cards = found.get("NetworkInfo", {}).get("NetworkCards", ())
                gigabits = sum(c.get("BaselineBandwidthInGbps", 0) for c in cards)
                self._capacities[key] = Capacity(
                    memory_bytes=found["MemoryInfo"]["SizeInMiB"] * 1024**2 * extra,
                    vcpus=found["VCpuInfo"]["DefaultVCpus"],
                    network_bytes=gigabits * 1e9 / 8 or None,
                )
        return self._capacities[key]

    def _max_connections(
        self, db: Database, memory: float | None, min_acu: float | None
    ) -> float | None:
        engine = db.attributes["engine"]
        parameter = _CONNECTION_PARAMETER.get(engine, "max_connections")
        for group in db.raw.get("DBParameterGroups", ()):
            chosen = self._chosen_parameters(db.target, group["DBParameterGroupName"])
            if parameter in chosen:
                value = chosen[parameter]
                return float(value) if value.isdigit() and int(value) else None
        if memory is None:
            return None
        limit = default_connections(engine, db.raw.get("EngineVersion", ""), memory)
        if engine == "aurora-postgresql" and min_acu is not None and min_acu <= 0.5:
            return min(limit or 0, 2000)
        return limit

    def _chosen_parameters(self, target: Target, group: str) -> dict[str, str]:
        """Parameters the user changed. Default groups cannot be changed, so are not asked about."""
        if group.startswith("default."):
            return {}
        key = (target, group)
        if key not in self._parameters:
            pages = (
                self._clients.get("rds", target)
                .get_paginator("describe_db_parameters")
                .paginate(DBParameterGroupName=group, Source="user")
            )
            self._parameters[key] = {
                p["ParameterName"]: p["ParameterValue"]
                for page in pages
                for p in page["Parameters"]
                if "ParameterValue" in p
            }
        return self._parameters[key]


def default_connections(engine: str, version: str, memory: float) -> float | None:
    """RDS's default connection limit, from AWS's formulas. None if the engine sets no limit."""
    if engine == "aurora-mysql":
        # Fits AWS's table of limits per instance class.
        doublings = math.log2(memory / GIB)
        return max(45 * doublings, 1000 * (doublings - 3))
    # RDS keeps some memory for itself. AWS does not publish how much. This fits its two examples:
    # about 60 MySQL connections on 1 GiB, and about 630 on 8 GiB.
    usable = memory - (273 * 1024**2 + 0.045 * memory)
    if engine in ("postgres", "aurora-postgresql"):
        return min(usable // 9531392, 5000)
    if engine == "mysql" or (engine == "mariadb" and version.startswith("10.4")):
        return min(usable // 12582880, 16000)
    if engine == "mariadb":
        return min(usable // 25165760, 12000)
    if engine == "oracle":
        return min(usable // 9868951, 20000)
    return None


def _engine(raw: Mapping[str, Any]) -> str | None:
    """Drop editions: sqlserver-se and oracle-ee become sqlserver and oracle."""
    name = str(raw["Engine"])
    if name.startswith("aurora"):
        return "aurora-postgresql" if name == "aurora-postgresql" else "aurora-mysql"
    return next((e for e in ENGINES if name == e or name.startswith(f"{e}-")), None)


def _database(target: Target, kind: str, raw: Mapping[str, Any], **extra: Any) -> Database | None:
    engine = _engine(raw)
    if engine is None:
        return None  # DocumentDB and Neptune share this API but are other services.
    identifier = "DBClusterIdentifier" if kind == "cluster" else "DBInstanceIdentifier"
    return Database(
        target=target,
        service="rds",
        kind=kind,
        name=raw[identifier],
        tags={t["Key"]: t.get("Value", "") for t in raw.get("TagList", ())},
        attributes={"engine": engine},
        raw=raw,
        **extra,
    )


def _instance(
    target: Target, raw: Mapping[str, Any], clusters: Mapping[str, Mapping[str, Any]]
) -> Database | None:
    parent = raw.get("DBClusterIdentifier")
    return _database(target, "instance", raw, cluster=clusters.get(parent) if parent else None)


def _cluster(
    target: Target, raw: Mapping[str, Any], instances: Mapping[str, Mapping[str, Any]]
) -> Database | None:
    writer = instances.get(_writer(raw) or "", {})
    return _database(target, "cluster", raw, writer_class=writer.get("DBInstanceClass"))


def _writer(cluster: Mapping[str, Any]) -> str | None:
    members = cluster.get("DBClusterMembers", ())
    return next((m["DBInstanceIdentifier"] for m in members if m["IsClusterWriter"]), None)
