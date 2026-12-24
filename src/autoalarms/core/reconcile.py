"""Compare the alarms that should exist with those that do, then fix the difference.

Every trigger ends here: a created, changed or deleted resource, the weekly refresh, and a changed
configuration differ only in scope.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from autoalarms.core.config import Config, ConfigError, ServiceConfig
from autoalarms.core.models import (
    AlarmSettings,
    AlarmSpec,
    ExistingAlarm,
    Resource,
    ResourceKey,
    Target,
)
from autoalarms.core.ports import AlarmStore, NotReady, Service
from autoalarms.core.selectors import skips
from autoalarms.core.settings import alarms_for, unreachable

_OFF = ServiceConfig(enabled=False)


@dataclass
class Report:
    """What one run did, or would do in a dry run. Alarms are listed by name."""

    dry_run: bool = False
    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    obsolete: list[str] = field(default_factory=list)
    """Alarms nothing needs any more, that were left in place."""
    skipped: list[str] = field(default_factory=list)
    not_ready: list[ResourceKey] = field(default_factory=list)
    """Resources to check again shortly."""
    problems: list[str] = field(default_factory=list)
    retry: bool = False
    """True if a problem may go away by itself, such as a refused or failed cloud call."""

    def failed(self, problem: str) -> None:
        self.problems.append(problem)
        self.retry = True

    @property
    def writes(self) -> int:
        return len(self.created) + len(self.updated) + len(self.deleted)


def reconcile(
    config: Config,
    service: Service,
    store: AlarmStore,
    target: Target,
    only: ResourceKey | None = None,
) -> Report:
    """Reconcile one service in one target, or a single resource of it."""
    report = Report(dry_run=config.dry_run)
    prefix = f"{config.alarm_prefix}/{service.name}/"
    scope = f"{prefix}{only.kind}/{only.name}/" if only else prefix

    # Alarms first. A resource created between the two listings is then seen without its alarms,
    # which is harmless, instead of its alarms being seen without their resource.
    try:
        existing = {a.spec.name: a for a in store.list_alarms(target, scope)}
    except Exception as error:
        report.failed(f"could not list alarms, so nothing was changed: {_brief(error)}")
        return report
    try:
        resources, complete = _find(service, target, only)
    except Exception as error:
        report.failed(f"could not list resources, so nothing was changed: {_brief(error)}")
        return report
    if not complete:
        report.failed("the resource list was incomplete, so no alarm counts as obsolete")

    settings = config.services.get(service.name, _OFF)
    desired: dict[str, AlarmSpec] = {}
    undecided: set[ResourceKey] = set()
    for resource in resources:
        try:
            specs = _desired(prefix, settings, service, resource)
        except NotReady:
            report.not_ready.append(resource.key)
            undecided.add(resource.key)
        except ConfigError as error:
            report.problems += error.problems
            undecided.add(resource.key)
        except Exception as error:
            report.failed(f"{resource.name}: {_brief(error)}")
            undecided.add(resource.key)
        else:
            desired.update({spec.name: spec for spec in specs})
            if resource.changing and specs:
                report.not_ready.append(resource.key)
            if settings.enabled:
                report.problems += unreachable(settings, resource)

    _write(config, store, target, desired, existing, report)
    if complete:
        obsolete = [
            alarm
            for name, alarm in existing.items()
            if name not in desired
            and alarm.owned
            and alarm.spec.resource not in undecided
            # Names may contain slashes, so "shop" also lists the alarms of "shop/web".
            and only in (None, alarm.spec.resource)
        ]
        _retire(config, store, target, obsolete, report)
    return report


def _find(
    service: Service, target: Target, only: ResourceKey | None
) -> tuple[Sequence[Resource], bool]:
    if only is None:
        listing = service.list_resources(target)
        return listing.resources, listing.complete
    resource = service.get_resource(target, only)
    return ([resource] if resource else []), True


def _desired(
    prefix: str, config: ServiceConfig, service: Service, resource: Resource
) -> list[AlarmSpec]:
    settings = alarms_for(config, resource, service.rules(resource)) if config.enabled else []
    return [service.build(resource, s, _name(prefix, resource, s)) for s in settings]


def _name(prefix: str, resource: Resource, settings: AlarmSettings) -> str:
    """Stable for the life of the resource: no threshold, no size, nothing that changes."""
    whose = f"{resource.name}/{settings.part}" if settings.part else resource.name
    return f"{prefix}{resource.kind}/{whose}/{settings.rule_id}/{settings.severity}"


def _write(
    config: Config,
    store: AlarmStore,
    target: Target,
    desired: dict[str, AlarmSpec],
    existing: dict[str, ExistingAlarm],
    report: Report,
) -> None:
    for name, spec in desired.items():
        current = existing.get(name)
        tags = current.tags if current else store.tags_for(target, spec)
        if any(skips(m, name, spec.metric, spec.dimensions, tags) for m in config.skip):
            report.skipped.append(name)
        elif current and not current.owned:
            report.problems.append(f"{name}: an alarm with this name exists but is not ours")
        elif current and current.spec == spec:
            report.unchanged.append(name)
        else:
            try:
                if not config.dry_run:
                    store.put(target, spec)
            except Exception as error:
                report.failed(f"{name}: could not be written: {_brief(error)}")
            else:
                (report.updated if current else report.created).append(name)


def _retire(
    config: Config,
    store: AlarmStore,
    target: Target,
    obsolete: Sequence[ExistingAlarm],
    report: Report,
) -> None:
    names = []
    for alarm in obsolete:
        spec = alarm.spec
        if any(skips(m, spec.name, spec.metric, spec.dimensions, alarm.tags) for m in config.skip):
            report.skipped.append(spec.name)
        else:
            names.append(spec.name)
    if not names or not config.delete_obsolete:
        report.obsolete += names
        return
    if len(names) > config.max_deletions_per_run:
        report.obsolete += names
        report.problems.append(
            f"{len(names)} alarms look obsolete, more than max_deletions_per_run "
            f"({config.max_deletions_per_run}), so none were deleted"
        )
        return
    try:
        if not config.dry_run:
            store.delete(target, names)
    except Exception as error:
        report.obsolete += names
        report.failed(f"obsolete alarms could not be deleted: {_brief(error)}")
    else:
        report.deleted += names


def _brief(error: Exception) -> str:
    return f"{type(error).__name__}: {error}"
