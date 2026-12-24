"""The things AutoAlarms reasons about, independent of any cloud."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class Severity(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"


@dataclass(frozen=True)
class Target:
    """Where a resource and its alarms live."""

    account: str
    region: str


@dataclass(frozen=True)
class Resource:
    """A monitored resource, as described by a provider."""

    target: Target
    service: str
    kind: str
    """What it is within the service, such as ``instance`` or ``cluster``."""
    name: str
    tags: Mapping[str, str] = field(default_factory=dict)
    attributes: Mapping[str, str] = field(default_factory=dict)
    """Normalised facts used for matching, such as ``engine``."""
    parent: str = ""
    """Name of the resource this one is part of. Patterns for the parent also match this one."""
    label: str = ""
    """What people call it, if its name is an ID. May change or be shared. Patterns match it too."""
    has_parts: bool = True
    """False if this kind of resource normally has parts, such as brokers, but this one has none."""
    changing: bool = False
    """True while a change is under way. Its alarms are kept up to date, and checked again later."""

    @property
    def key(self) -> "ResourceKey":
        return ResourceKey(self.kind, self.name)

    @property
    def title(self) -> str:
        return f"{self.label} ({self.name})" if self.label else self.name


@dataclass(frozen=True)
class Rule:
    """A built-in alarm that applies to a resource, with the defaults for that resource."""

    id: str
    threshold: float
    fires_when_low: bool
    suggested_warning: float | None = None
    period: int = 60
    evaluation_periods: int = 5
    datapoints_to_alarm: int = 5
    part: str = ""
    """Which part of the resource it watches, if a rule has an alarm for each, such as a disk."""


@dataclass(frozen=True)
class CustomMetric:
    """What a user-defined alarm watches."""

    metric: str
    statistic: str
    comparison: str
    when_missing: str
    dimensions: Mapping[str, str]
    namespace: str = ""
    """Where the metric lives, if not where the service's own metrics do."""


@dataclass(frozen=True)
class ResourceKey:
    """Identifies a resource within one target and service."""

    kind: str
    name: str


@dataclass(frozen=True)
class AlarmSpec:
    """Everything that defines an alarm in the cloud. Equal specs mean nothing to update."""

    name: str
    resource: ResourceKey
    metric: str
    namespace: str
    dimensions: Mapping[str, str]
    statistic: str
    comparison: str
    threshold: float
    period: int
    evaluation_periods: int
    datapoints_to_alarm: int
    when_missing: str
    severity: Severity
    description: str
    expression: str = ""
    """If set, the alarm watches this formula over ``inputs`` instead of ``metric`` alone."""
    inputs: Mapping[str, str] = field(default_factory=dict)
    """Formula variable to metric name. Variable ``a`` is always ``metric``."""


@dataclass(frozen=True)
class ExistingAlarm:
    """An alarm found in the cloud under our name prefix."""

    spec: AlarmSpec
    tags: Mapping[str, str]
    owned: bool
    """True only if the alarm carries our ownership tag."""


@dataclass(frozen=True)
class AlarmSettings:
    """The final settings of one alarm on one resource."""

    rule_id: str
    severity: Severity
    threshold: float
    period: int
    evaluation_periods: int
    datapoints_to_alarm: int
    custom: CustomMetric | None = None
    part: str = ""
    """Which part of the resource it watches. Empty for the whole."""
