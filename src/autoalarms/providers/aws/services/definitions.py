"""Built-in alarms as data, shared by every service."""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from autoalarms.core.models import AlarmSettings, AlarmSpec, Resource, Rule

logger = logging.getLogger(__name__)

AWS = "AWS recommendation"
GUIDANCE = "AWS guidance"
OURS = "AutoAlarms default"


@dataclass(frozen=True)
class Definition[F]:
    """One alarm. ``F`` holds what the service knows about a resource."""

    id: str
    metric: str
    comparison: str
    threshold: float
    points: int
    source: str
    summary: str
    applies: Callable[[F], bool]
    scale: Callable[[F], float | None] = lambda _: 1
    """Multiplier from the configured unit to CloudWatch's. None if it cannot be known."""
    special: Callable[[F], tuple[float, str] | None] = lambda _: None
    """A different default threshold, and its source, for some resources."""
    statistic: str = "Average"
    period: int = 60
    warning: float | None = None
    dimensions: Mapping[str, str] = field(default_factory=dict)
    expression: str = ""
    inputs: Mapping[str, str] = field(default_factory=dict)

    def default(self, facts: F) -> tuple[float, str]:
        return self.special(facts) or (self.threshold, self.source)


def percent_of(total: float | None) -> float | None:
    return total / 100 if total else None


def rules_for[F](definitions: Sequence[Definition[F]], facts: F, name: str) -> list[Rule]:
    """The alarms that apply to a resource, with its defaults."""
    rules = []
    for definition in definitions:
        if not definition.applies(facts):
            continue
        if definition.scale(facts) is None:
            logger.warning("%s: no limit known, so no %s alarm", name, definition.id)
            continue
        rules.append(
            Rule(
                id=definition.id,
                threshold=definition.default(facts)[0],
                fires_when_low=definition.comparison.startswith("<"),
                suggested_warning=definition.warning,
                period=definition.period,
                evaluation_periods=definition.points,
                datapoints_to_alarm=definition.points,
            )
        )
    return rules


def built_in[F](
    definition: Definition[F],
    facts: F,
    settings: AlarmSettings,
    resource: Resource,
    name: str,
    namespace: str,
    dimensions: Mapping[str, str],
) -> AlarmSpec:
    """The CloudWatch alarm for a built-in rule."""
    default, source = definition.default(facts)
    origin = source if settings.threshold == default else "from your configuration"
    return AlarmSpec(
        name=name,
        resource=resource.key,
        metric=definition.metric,
        namespace=namespace,
        dimensions={**dimensions, **definition.dimensions},
        statistic=definition.statistic,
        comparison=definition.comparison,
        threshold=settings.threshold * (definition.scale(facts) or 1),
        period=settings.period,
        evaluation_periods=settings.evaluation_periods,
        datapoints_to_alarm=settings.datapoints_to_alarm,
        when_missing="missing",
        severity=settings.severity,
        description=f"{resource.title}: {definition.summary} Threshold: {origin}.",
        expression=definition.expression,
        inputs=definition.inputs,
    )


def custom(
    settings: AlarmSettings,
    resource: Resource,
    name: str,
    namespace: str,
    dimensions: Mapping[str, str],
) -> AlarmSpec:
    """The CloudWatch alarm for a user's own rule."""
    assert settings.custom
    return AlarmSpec(
        name=name,
        resource=resource.key,
        metric=settings.custom.metric,
        namespace=namespace,
        dimensions={**settings.custom.dimensions, **dimensions},
        statistic=settings.custom.statistic,
        comparison=settings.custom.comparison,
        threshold=settings.threshold,
        period=settings.period,
        evaluation_periods=settings.evaluation_periods,
        datapoints_to_alarm=settings.datapoints_to_alarm,
        when_missing=settings.custom.when_missing,
        severity=settings.severity,
        description=f"Custom alarm {settings.rule_id} on {resource.title}.",
    )
