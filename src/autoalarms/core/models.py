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


@dataclass(frozen=True)
class CustomMetric:
    """What a user-defined alarm watches."""

    metric: str
    statistic: str
    comparison: str
    when_missing: str
    dimensions: Mapping[str, str]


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
