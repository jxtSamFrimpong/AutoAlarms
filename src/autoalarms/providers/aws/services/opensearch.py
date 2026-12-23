"""Watch OpenSearch Service domains, including those that still run Elasticsearch."""

from collections.abc import Mapping
from typing import Any

from botocore.exceptions import ClientError

from autoalarms.core.models import Resource, Target
from autoalarms.core.ports import Listing
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.hardware import Hardware
from autoalarms.providers.aws.services.opensearch_rules import DEFINITIONS, Facts
from autoalarms.providers.aws.services.regional import Regional

_AT_ONCE = 5
"""Most domains AWS describes in one call."""


class OpenSearch(Regional[Facts]):
    name = "opensearch"
    namespace = "AWS/ES"
    definitions = DEFINITIONS

    def __init__(self, clients: Clients) -> None:
        super().__init__(clients)
        self._hardware = Hardware(clients)

    def list_resources(self, target: Target) -> Listing:
        api = self._clients.get("opensearch", target)
        names = [d["DomainName"] for d in api.list_domain_names()["DomainNames"]]
        found = []
        for start in range(0, len(names), _AT_ONCE):
            some = names[start : start + _AT_ONCE]
            for domain in api.describe_domains(DomainNames=some)["DomainStatusList"]:
                found.append(self._domain(target, api, domain))
        return Listing(found)

    def dimensions(self, resource: Resource) -> Mapping[str, str]:
        return {"DomainName": resource.name, "ClientId": resource.target.account}

    def _domain(self, target: Target, api: Any, domain: Mapping[str, Any]) -> Resource:
        busy = bool(domain.get("Processing") or domain.get("UpgradeProcessing"))
        reachable = "Endpoint" in domain or "Endpoints" in domain or "EndpointV2" in domain
        usable = bool(domain.get("Created")) and not domain.get("Deleted")
        usable = usable and (reachable or not busy)  # A new domain is busy and has no endpoint yet.
        tags = self._tags(api, domain["ARN"]) if usable else None
        engine = str(domain.get("EngineVersion", "OpenSearch")).split("_")[0].lower()
        resource = Resource(
            target=target,
            service=self.name,
            kind="domain",
            name=domain["DomainName"],
            tags=tags or {},
            attributes={"engine": engine},
            changing=busy,
        )
        return self._add(resource, None if tags is None else self._facts_of(target, domain))

    def _facts_of(self, target: Target, domain: Mapping[str, Any]) -> Facts:
        cluster, disk = domain["ClusterConfig"], domain.get("EBSOptions", {})
        data = cluster.get("InstanceCount", 1)
        masters = cluster.get("DedicatedMasterCount", 0) if _on(cluster, "DedicatedMaster") else 0
        warm = cluster.get("WarmCount", 0) if _on(cluster, "Warm") else 0
        others = sum(
            option.get("NodeConfig", {}).get("Count", 0)
            for option in cluster.get("NodeOptions", ())
            if option.get("NodeConfig", {}).get("Enabled")
        )
        # r6g.large.search, or r6g.large.elasticsearch in older descriptions
        size = cluster.get("InstanceType", "").rsplit(".", 1)[0]
        capacity = self._hardware.capacity(target, f"search.{size}")
        return Facts(
            data_nodes=data,
            all_nodes=data + masters + warm + others,
            memory_bytes=capacity.memory_bytes if capacity else None,
            volume_gib=disk.get("VolumeSize") if disk.get("EBSEnabled") else None,
            masters=masters > 0,
            warm=warm > 0,
            cold=bool(cluster.get("ColdStorageOptions", {}).get("Enabled")),
            encrypted=bool(domain.get("EncryptionAtRestOptions", {}).get("Enabled")),
        )

    def _tags(self, api: Any, arn: str) -> dict[str, str] | None:
        try:
            tags = api.list_tags(ARN=arn)["TagList"]
        except ClientError as error:
            if error.response["Error"]["Code"] == "ResourceNotFoundException":
                return None  # It went away while we were looking.
            raise
        return {t["Key"]: t.get("Value", "") for t in tags}


def _on(cluster: Mapping[str, Any], feature: str) -> bool:
    return bool(cluster.get(f"{feature}Enabled"))
