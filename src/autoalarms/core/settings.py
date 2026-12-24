"""Work out the final alarm settings for one resource."""

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from autoalarms.core.config import ConfigError, ServiceConfig
from autoalarms.core.models import AlarmSettings, CustomMetric, Resource, Rule, Severity
from autoalarms.core.selectors import is_covered, matches

logger = logging.getLogger(__name__)

_CUSTOM_DEFAULTS = {
    "enabled": True,
    "period": 60,
    "evaluation_periods": 5,
    "datapoints_to_alarm": 5,
    "severity": "critical",
    "when_missing": "missing",
    "dimensions": {},
}


def alarms_for(
    config: ServiceConfig, resource: Resource, rules: Iterable[Rule]
) -> list[AlarmSettings]:
    """Return every alarm the resource should have.

    ``rules`` are the built-in alarms that apply to this resource. Settings merge field by field:
    the rule's defaults, then the service's settings, then each matching override in order.
    """
    if not config.enabled or not is_covered(config.include, config.exclude, resource):
        return []
    overrides = [o for o in config.overrides if matches(o["match"], resource)]
    rules = list(rules)

    result: list[AlarmSettings] = []
    problems: list[str] = []
    for rule in rules:
        changes = _layers("alarms", rule.id, config.alarms, overrides)
        result += _built_in(rule, changes, resource, problems)
    for alarm_id in config.custom_alarms:
        changes = _layers("custom_alarms", alarm_id, config.custom_alarms, overrides)
        result += _custom(alarm_id, changes, resource, problems)
    if problems:
        raise ConfigError(problems)

    configured = set(config.alarms).union(*(o.get("alarms", {}) for o in overrides))
    for alarm_id in sorted(configured - {rule.id for rule in rules}):
        logger.info("%s does not apply to %s; skipped", alarm_id, resource.name)
    return result


def unreachable(config: ServiceConfig, resource: Resource) -> list[str]:
    """Custom alarms that silently miss a resource, because they are for parts it does not have."""
    if resource.has_parts or not is_covered(config.include, config.exclude, resource):
        return []
    overrides = [o for o in config.overrides if matches(o["match"], resource)]
    problems = []
    for alarm_id in config.custom_alarms:
        layers = _layers("custom_alarms", alarm_id, config.custom_alarms, overrides)
        merged = _merge(_CUSTOM_DEFAULTS, layers)
        if merged["enabled"] and merged["level"] != resource.kind:
            problems.append(
                f"{resource.name}: custom alarm {alarm_id} does not reach it, because it is "
                f"for each {merged['level']}. "
                f"Use 'level: {resource.kind}', or switch the alarm off here"
            )
    return problems


def _layers(
    section: str, alarm_id: str, base: Mapping[str, Any], overrides: Iterable[Mapping[str, Any]]
) -> list[Mapping[str, Any]]:
    layers = [base.get(alarm_id, {})]
    layers += [o.get(section, {}).get(alarm_id, {}) for o in overrides]
    return layers


def _merge(defaults: Mapping[str, Any], layers: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    merged = dict(defaults)
    for layer in layers:
        changes = dict(layer)
        if "warning" in changes:
            changes["warning"] = {**merged.get("warning", {}), **changes["warning"]}
        if "evaluation_periods" in changes:
            # Changing the window alone means every datapoint in it, not the old count.
            changes.setdefault("datapoints_to_alarm", changes["evaluation_periods"])
        merged.update(changes)
    return merged


def _built_in(
    rule: Rule, layers: Iterable[Mapping[str, Any]], resource: Resource, problems: list[str]
) -> list[AlarmSettings]:
    defaults = {
        "enabled": True,
        "threshold": rule.threshold,
        "period": rule.period,
        "evaluation_periods": rule.evaluation_periods,
        "datapoints_to_alarm": rule.datapoints_to_alarm,
        "warning": {"enabled": False, "threshold": rule.suggested_warning},
    }
    merged = _merge(defaults, layers)
    if not merged["enabled"]:
        return []
    where = f"{resource.name}: {rule.id}"
    _check_window(merged, where, problems)
    alarms = [_settings(rule.id, Severity.CRITICAL, merged["threshold"], merged, part=rule.part)]

    warning = merged["warning"]
    if warning["enabled"]:
        early, late = warning["threshold"], merged["threshold"]
        if early is None:
            problems.append(f"{where}: the warning needs a threshold")
        elif early == late or (early < late) == rule.fires_when_low:
            side = "above" if rule.fires_when_low else "below"
            problems.append(f"{where}: the warning threshold must be {side} the critical one")
        else:
            alarms.append(_settings(rule.id, Severity.WARNING, early, merged, part=rule.part))
    return alarms


def _custom(
    alarm_id: str, layers: Iterable[Mapping[str, Any]], resource: Resource, problems: list[str]
) -> list[AlarmSettings]:
    merged = _merge(_CUSTOM_DEFAULTS, layers)
    if not merged["enabled"] or merged["level"] != resource.kind:
        return []
    _check_window(merged, f"{resource.name}: {alarm_id}", problems)
    metric = CustomMetric(
        metric=merged["metric"],
        statistic=merged["statistic"],
        comparison=merged["comparison"],
        when_missing=merged["when_missing"],
        dimensions=merged["dimensions"],
        namespace=merged.get("namespace", ""),
    )
    return [_settings(alarm_id, Severity(merged["severity"]), merged["threshold"], merged, metric)]


def _check_window(merged: Mapping[str, Any], where: str, problems: list[str]) -> None:
    if merged["datapoints_to_alarm"] > merged["evaluation_periods"]:
        problems.append(f"{where}: datapoints_to_alarm must not exceed evaluation_periods")


def _settings(
    rule_id: str,
    severity: Severity,
    threshold: float,
    merged: Mapping[str, Any],
    custom: CustomMetric | None = None,
    part: str = "",
) -> AlarmSettings:
    return AlarmSettings(
        rule_id=rule_id,
        severity=severity,
        threshold=threshold,
        period=merged["period"],
        evaluation_periods=merged["evaluation_periods"],
        datapoints_to_alarm=merged["datapoints_to_alarm"],
        custom=custom,
        part=part,
    )
