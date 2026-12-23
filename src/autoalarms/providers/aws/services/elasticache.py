"""Watch ElastiCache nodes and serverless caches."""

from collections.abc import Callable, Iterator, Mapping, Sequence
from typing import Any

from botocore.exceptions import ClientError

from autoalarms.core.models import AlarmSettings, AlarmSpec, Resource, ResourceKey, Rule, Target
from autoalarms.core.ports import Listing, NotReady
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.definitions import built_in, custom, rules_for
from autoalarms.providers.aws.services.elasticache_rules import BY_ID, DEFINITIONS, GIB, Facts
from autoalarms.providers.aws.services.hardware import Hardware

_ONLY_NODE = "0001"
"""Valkey and Redis clusters have one node each, and this is always its number."""
_COMING_OR_GOING = {"creating", "deleting"}
_BROKEN = {"create-failed", "restore-failed"}


class ElastiCache:
    """Implements the Service port.

    Like MSK, ElastiCache mostly announces the start of an operation, so every trigger looks at the
    whole region until nothing is changing.
    """

    name = "elasticache"

    def __init__(self, clients: Clients) -> None:
        self._clients = clients
        self._hardware = Hardware(clients)
        self._facts: dict[tuple[Target, ResourceKey], Facts | None] = {}

    def list_resources(self, target: Target) -> Listing:
        api = self._clients.get("elasticache", target)
        found: list[Resource] = []
        for page in api.get_paginator("describe_replication_groups").paginate():
            for group in page["ReplicationGroups"]:
                found += self._group(target, api, group)
        alone = api.get_paginator("describe_cache_clusters").paginate(
            ShowCacheClustersNotInReplicationGroups=True
        )
        for page in alone:
            for cluster in page["CacheClusters"]:
                found += self._cluster(target, api, cluster)
        for page in api.get_paginator("describe_serverless_caches").paginate():
            for cache in page["ServerlessCaches"]:
                found += self._serverless(target, api, cache)
        return Listing(found)

    def get_resource(self, target: Target, key: ResourceKey) -> Resource | None:
        return next((r for r in self.list_resources(target).resources if r.key == key), None)

    def related(self, target: Target, key: ResourceKey) -> Sequence[ResourceKey]:
        return ()

    def rules(self, resource: Resource) -> list[Rule]:
        facts = self._facts[resource.target, resource.key]
        if facts is None:
            raise NotReady
        return rules_for(DEFINITIONS, facts, resource.name)

    def build(self, resource: Resource, settings: AlarmSettings, name: str) -> AlarmSpec:
        if resource.kind == "serverless":
            dimensions = {"clusterId": resource.name}
        else:
            cluster, _, node = resource.name.partition("/")
            dimensions = {"CacheClusterId": cluster, "CacheNodeId": node or _ONLY_NODE}
        if settings.custom:
            return custom(settings, resource, name, "AWS/ElastiCache", dimensions)
        facts = self._facts[resource.target, resource.key]
        assert facts
        definition = BY_ID[settings.rule_id]
        return built_in(definition, facts, settings, resource, name, "AWS/ElastiCache", dimensions)

    def _group(self, target: Target, api: Any, group: Mapping[str, Any]) -> Iterator[Resource]:
        name, engine = group["ReplicationGroupId"], group.get("Engine", "redis")
        shards = group.get("NodeGroups", ())
        members = [m["CacheClusterId"] for s in shards for m in s.get("NodeGroupMembers", ())]
        yield from self._make(
            target,
            api,
            group["ARN"],
            group["Status"],
            whole=name,
            kind="node",
            names=members or group.get("MemberClusters", ()),
            facts=lambda: Facts(
                kind="node",
                engine=engine,
                vcpus=self._vcpus(target, group["CacheNodeType"]),
                has_replicas=len(members) > len(shards),
            ),
            engine=engine,
        )

    def _cluster(self, target: Target, api: Any, cluster: Mapping[str, Any]) -> Iterator[Resource]:
        name, engine = cluster["CacheClusterId"], cluster["Engine"]
        numbers = [f"{n:04}" for n in range(1, cluster["NumCacheNodes"] + 1)]
        if "CacheNodes" in cluster:
            numbers = [n["CacheNodeId"] for n in cluster["CacheNodes"]]
        names = [f"{name}/{n}" for n in numbers] if engine == "memcached" else [name]
        yield from self._make(
            target,
            api,
            cluster["ARN"],
            cluster["CacheClusterStatus"],
            whole=name,
            kind="node",
            names=names,
            facts=lambda: Facts(
                kind="node", engine=engine, vcpus=self._vcpus(target, cluster["CacheNodeType"])
            ),
            engine=engine,
        )

    def _serverless(self, target: Target, api: Any, cache: Mapping[str, Any]) -> Iterator[Resource]:
        name, engine = cache["ServerlessCacheName"], cache["Engine"]
        limit = cache.get("CacheUsageLimits", {}).get("DataStorage", {}).get("Maximum")
        yield from self._make(
            target,
            api,
            cache["ARN"],
            cache["Status"].lower(),
            whole=name,
            kind="serverless",
            names=[name],
            facts=lambda: Facts(
                kind="serverless",
                engine=engine,
                storage_limit_bytes=limit * GIB if limit else None,
            ),
            engine=engine,
        )

    def _make(
        self,
        target: Target,
        api: Any,
        arn: str,
        status: str,
        whole: str,
        kind: str,
        names: Sequence[str],
        facts: Callable[[], Facts],
        engine: str,
    ) -> Iterator[Resource]:
        """One resource per name, or a placeholder that says to look again."""
        if status in _BROKEN:
            return
        tags = None if status in _COMING_OR_GOING else self._tags(api, arn)
        # Without tags we cannot tell what the user wants, so existing alarms stay as they are.
        known = facts() if tags is not None else None
        if known is None and not names:
            names = [whole]
        for name in names:
            made = Resource(
                target=target,
                service=self.name,
                kind=kind,
                name=name,
                tags=tags or {},
                attributes={"engine": engine},
                parent=whole if name != whole else "",
                has_parts=kind != "serverless",
                changing=status == "modifying",
            )
            self._facts[target, made.key] = known
            yield made

    def _tags(self, api: Any, arn: str) -> dict[str, str] | None:
        """None while ElastiCache refuses to say, which it does during some changes."""
        try:
            tags = api.list_tags_for_resource(ResourceName=arn)["TagList"]
        except ClientError as error:
            code = error.response["Error"]["Code"]
            if code.startswith("Invalid") and "State" in code:
                return None
            if "NotFound" in code:
                return None  # It went away while we were looking.
            raise
        return {t["Key"]: t.get("Value", "") for t in tags}

    def _vcpus(self, target: Target, node_type: str) -> int | None:
        capacity = self._hardware.capacity(target, node_type)
        return capacity.vcpus if capacity else None
