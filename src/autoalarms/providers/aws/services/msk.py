"""Watch MSK clusters and their brokers."""

from collections.abc import Mapping
from typing import Any

from autoalarms.core.models import Resource, Target
from autoalarms.core.ports import Listing
from autoalarms.providers.aws.services.msk_rules import DEFINITIONS, Facts
from autoalarms.providers.aws.services.regional import Regional

_CHANGING = {"CREATING", "DELETING"}


class Msk(Regional[Facts]):
    name = "msk"
    namespace = "AWS/Kafka"
    definitions = DEFINITIONS

    def list_resources(self, target: Target) -> Listing:
        kafka = self._clients.get("kafka", target)
        found: list[Resource] = []
        for page in kafka.get_paginator("list_clusters_v2").paginate():
            for cluster in page["ClusterInfoList"]:
                found += self._describe(target, kafka, cluster)
        return Listing(found)

    def dimensions(self, resource: Resource) -> Mapping[str, str]:
        if resource.kind == "cluster":
            return {"Cluster Name": resource.name}
        cluster, _, broker = resource.name.rpartition("/")
        return {"Cluster Name": cluster, "Broker ID": broker}

    def _describe(self, target: Target, kafka: Any, cluster: Mapping[str, Any]) -> list[Resource]:
        """The cluster, followed by its brokers if it has any we can see."""
        name, state = cluster["ClusterName"], cluster["State"]
        details = cluster.get("Provisioned")
        kind = "serverless"
        size = ""
        if details:
            size = details["BrokerNodeGroupInfo"]["InstanceType"]
            kind = "express" if size.startswith("express.") else "standard"

        def resource(level: str, own_name: str, facts: Facts | None) -> Resource:
            made = Resource(
                target=target,
                service=self.name,
                kind=level,
                name=own_name,
                tags=cluster.get("Tags", {}),
                attributes={"broker_type": kind},
                parent=name if level == "broker" else "",
                has_parts=kind != "serverless",
                changing=state == "UPDATING",
            )
            return self._add(made, facts)

        if state in _CHANGING:
            return [resource("cluster", name, None)]
        if state == "FAILED":
            return []  # It never worked and never will: MSK only lets people delete it.
        found = [resource("cluster", name, Facts("cluster", kind))]
        if details:
            iam = details.get("ClientAuthentication", {}).get("Sasl", {}).get("Iam", {})
            facts = Facts(
                kind="broker",
                broker_type=kind,
                size=size,
                detailed=details.get("EnhancedMonitoring", "DEFAULT") != "DEFAULT",
                iam=bool(iam.get("Enabled")),
            )
            found += [
                resource("broker", f"{name}/{broker}", facts)
                for broker in self._brokers(kafka, cluster["ClusterArn"])
            ]
        return found

    def _brokers(self, kafka: Any, arn: str) -> list[int]:
        """Broker numbers. They need not be consecutive once brokers have been removed."""
        pages = kafka.get_paginator("list_nodes").paginate(ClusterArn=arn)
        nodes = [node for page in pages for node in page["NodeInfoList"]]
        return sorted(int(n["BrokerNodeInfo"]["BrokerId"]) for n in nodes if "BrokerNodeInfo" in n)
