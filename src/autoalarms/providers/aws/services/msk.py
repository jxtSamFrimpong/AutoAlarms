"""Watch MSK clusters and their brokers."""

from collections.abc import Mapping, Sequence
from typing import Any

from autoalarms.core.models import AlarmSettings, AlarmSpec, Resource, ResourceKey, Rule, Target
from autoalarms.core.ports import Listing, NotReady
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.definitions import built_in, custom, rules_for
from autoalarms.providers.aws.services.msk_rules import BY_ID, DEFINITIONS, Facts

_CHANGING = {"CREATING", "DELETING"}


class Msk:
    """Implements the Service port.

    MSK announces only the start of an operation, and an account has few clusters. So every trigger
    looks at the whole region, again and again until nothing is being created or deleted.
    """

    name = "msk"

    def __init__(self, clients: Clients) -> None:
        self._clients = clients
        self._facts: dict[tuple[Target, ResourceKey], Facts | None] = {}

    def list_resources(self, target: Target) -> Listing:
        kafka = self._clients.get("kafka", target)
        found: list[Resource] = []
        for page in kafka.get_paginator("list_clusters_v2").paginate():
            for cluster in page["ClusterInfoList"]:
                found += self._describe(target, kafka, cluster)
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
        dimensions = {"Cluster Name": resource.name}
        if resource.kind == "broker":
            cluster, _, broker = resource.name.rpartition("/")
            dimensions = {"Cluster Name": cluster, "Broker ID": broker}
        if settings.custom:
            return custom(settings, resource, name, "AWS/Kafka", dimensions)
        facts = self._facts[resource.target, resource.key]
        assert facts
        definition = BY_ID[settings.rule_id]
        return built_in(definition, facts, settings, resource, name, "AWS/Kafka", dimensions)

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
            self._facts[target, made.key] = facts
            return made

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
