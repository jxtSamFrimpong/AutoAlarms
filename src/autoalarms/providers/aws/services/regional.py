"""Shared by services that are always checked a whole region at a time."""

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence

from autoalarms.core.models import AlarmSettings, AlarmSpec, Resource, ResourceKey, Rule, Target
from autoalarms.core.ports import Listing, NotReady
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.definitions import (
    Definition,
    built_in,
    custom,
    rules_for,
)


class Regional[F](ABC):
    """Most of the Service port, for services with few resources and vague events.

    They announce the start of an operation but not its end. So every trigger looks at the whole
    region, again and again until nothing is changing. Use a new object per run.
    """

    name: str
    namespace: str
    definitions: Sequence[Definition[F]]

    def __init__(self, clients: Clients) -> None:
        self._clients = clients
        self._facts: dict[tuple[Target, ResourceKey], F | None] = {}

    @abstractmethod
    def list_resources(self, target: Target) -> Listing: ...

    @abstractmethod
    def dimensions(self, resource: Resource) -> Mapping[str, str]:
        """What identifies the resource in CloudWatch."""

    def namespace_of(self, metric: str) -> str:
        return self.namespace

    def get_resource(self, target: Target, key: ResourceKey) -> Resource | None:
        return next((r for r in self.list_resources(target).resources if r.key == key), None)

    def related(self, target: Target, key: ResourceKey) -> Sequence[ResourceKey]:
        return ()

    def rules(self, resource: Resource) -> list[Rule]:
        return rules_for(self.definitions, self._known(resource), resource.name)

    def build(self, resource: Resource, settings: AlarmSettings, name: str) -> AlarmSpec:
        dimensions = self.dimensions(resource)
        if settings.custom:
            space = settings.custom.namespace or self.namespace_of(settings.custom.metric)
            return custom(settings, resource, name, space, dimensions)
        [definition] = [d for d in self.definitions if d.id == settings.rule_id]
        facts = self._known(resource)
        space = self.namespace_of(definition.metric)
        return built_in(definition, facts, settings, resource, name, space, dimensions)

    def _add(self, resource: Resource, facts: F | None) -> Resource:
        """Remember what is known about a resource. None means it is not ready for alarms."""
        self._facts[resource.target, resource.key] = facts
        return resource

    def _known(self, resource: Resource) -> F:
        facts = self._facts[resource.target, resource.key]
        if facts is None:
            raise NotReady
        return facts
