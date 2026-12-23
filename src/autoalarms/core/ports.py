"""What the engine needs from a cloud provider."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from autoalarms.core.models import (
    AlarmSettings,
    AlarmSpec,
    ExistingAlarm,
    Resource,
    ResourceKey,
    Rule,
    Target,
)


class NotReady(Exception):
    """The resource exists but is still changing. Try again later."""


@dataclass(frozen=True)
class Listing:
    resources: Sequence[Resource]
    complete: bool = True
    """False if anything might be missing. The engine then never treats absence as deletion."""


class Service(Protocol):
    """One kind of cloud service, such as RDS."""

    name: str

    def list_resources(self, target: Target) -> Listing: ...

    def get_resource(self, target: Target, key: ResourceKey) -> Resource | None:
        """Return None only if the cloud confirms the resource does not exist."""

    def related(self, target: Target, key: ResourceKey) -> Sequence[ResourceKey]:
        """Other resources whose alarms may change when this one does. Empty if it is gone."""

    def rules(self, resource: Resource) -> Iterable[Rule]:
        """The built-in alarms that apply to this resource. May raise NotReady."""

    def build(self, resource: Resource, settings: AlarmSettings, name: str) -> AlarmSpec:
        """Turn settings into a concrete alarm, converting units."""


class AlarmStore(Protocol):
    """Where alarms live."""

    def list_alarms(self, target: Target, prefix: str) -> Sequence[ExistingAlarm]:
        """Every alarm whose name starts with the prefix. Must raise rather than omit any."""

    def tags_for(self, target: Target, spec: AlarmSpec) -> Mapping[str, str]:
        """The tags a new alarm would be given."""

    def put(self, target: Target, spec: AlarmSpec) -> None: ...

    def delete(self, target: Target, names: Sequence[str]) -> None: ...
