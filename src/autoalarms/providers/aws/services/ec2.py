"""Watch EC2 instances and auto scaling groups."""

import re
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from botocore.exceptions import ClientError

from autoalarms.core.models import Resource, ResourceKey, Target
from autoalarms.core.ports import Listing
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.ec2_rules import DEFINITIONS, Facts
from autoalarms.providers.aws.services.hardware import Hardware
from autoalarms.providers.aws.services.regional import Regional

GROUP_TAG = "aws:autoscaling:groupName"
_GONE = {"shutting-down", "terminated"}
"""There is no way back from these. EC2 keeps listing such instances for about an hour."""
_GPU_CHECKS = {"p5", "p5e", "p5en", "p6-b200", "p6-b300"}
_COUNTS = {"GroupInServiceCapacity", "GroupDesiredCapacity"}
_PAGE = 200


class Ec2(Regional[Facts]):
    """Unlike other regional services, one instance or group can also be looked up alone."""

    name = "ec2"
    namespace = "AWS/EC2"
    definitions = DEFINITIONS

    def __init__(self, clients: Clients) -> None:
        super().__init__(clients)
        self._hardware = Hardware(clients)

    def list_resources(self, target: Target) -> Listing:
        return Listing([*self._instances(target), *self._groups(target)])

    def get_resource(self, target: Target, key: ResourceKey) -> Resource | None:
        if key.kind == "group":
            return next(self._groups(target, AutoScalingGroupNames=[key.name]), None)
        try:
            return next(self._instances(target, InstanceIds=[key.name]), None)
        except ClientError as error:
            if error.response["Error"]["Code"] == "InvalidInstanceID.NotFound":
                return None
            raise

    def dimensions(self, resource: Resource) -> Mapping[str, str]:
        kind = "AutoScalingGroupName" if resource.kind == "group" else "InstanceId"
        return {kind: resource.name}

    def namespace_of(self, metric: str) -> str:
        return "AWS/AutoScaling" if metric.startswith("Group") else self.namespace

    def _instances(self, target: Target, **which: Any) -> Iterator[Resource]:
        api = self._clients.get("ec2", target)
        # AWS does not allow a page size together with instance IDs.
        paging = {} if which else {"PaginationConfig": {"PageSize": _PAGE}}
        for page in api.get_paginator("describe_instances").paginate(**which, **paging):
            found = [
                i
                for reservation in page["Reservations"]
                for i in reservation["Instances"]
                if i["State"]["Name"] not in _GONE
            ]
            limited = _limited_credits(api, found)
            for instance in found:
                yield self._instance(target, instance, instance["InstanceId"] in limited)

    def _instance(self, target: Target, instance: Mapping[str, Any], limited: bool) -> Resource:
        size = instance["InstanceType"]
        tags = {t["Key"]: t["Value"] for t in instance.get("Tags", ())}
        capacity = self._hardware.capacity(target, f"ec2.{size}")
        group = tags.get(GROUP_TAG, "")
        resource = Resource(
            target=target,
            service=self.name,
            kind="instance",
            name=instance["InstanceId"],
            label=tags.get("Name", ""),
            tags=tags,
            attributes={"group_member": "yes" if group else "no"},
            parent=group,
        )
        facts = Facts(
            kind="instance",
            vcpus=capacity.vcpus if capacity else None,
            nitro=capacity.nitro if capacity else False,
            gpu_checks=size.split(".")[0] in _GPU_CHECKS,
            limited_credits=limited,
        )
        return self._add(resource, facts)

    def _groups(self, target: Target, **which: Any) -> Iterator[Resource]:
        api = self._clients.get("autoscaling", target)
        for page in api.get_paginator("describe_auto_scaling_groups").paginate(**which):
            for group in page["AutoScalingGroups"]:
                if group.get("Status"):  # Only set while the group is being deleted.
                    continue
                resource = Resource(
                    target=target,
                    service=self.name,
                    kind="group",
                    name=group["AutoScalingGroupName"],
                    tags={t["Key"]: t.get("Value", "") for t in group.get("Tags", ())},
                )
                sent = {m["Metric"] for m in group.get("EnabledMetrics", ())}
                yield self._add(resource, Facts(kind="group", counts_instances=sent >= _COUNTS))


def _limited_credits(api: Any, instances: Sequence[Mapping[str, Any]]) -> set[str]:
    """Which of these are slowed down, rather than billed, when they run out of credits."""
    ids = [i["InstanceId"] for i in instances if re.match(r"t\d", i["InstanceType"])]
    if not ids:
        return set()
    found = api.describe_instance_credit_specifications(InstanceIds=ids)
    specs = found["InstanceCreditSpecifications"]
    return {s["InstanceId"] for s in specs if s["CpuCredits"] == "standard"}
