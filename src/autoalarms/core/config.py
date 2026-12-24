"""Read and check configuration files.

Error messages never repeat a rejected value, because it may be a pasted secret.
"""

import json
from collections.abc import Hashable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from difflib import get_close_matches
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from autoalarms.core.models import Severity
from autoalarms.core.selectors import Match

GLOBAL_FILE = "autoalarms"
_SUFFIXES = (".yaml", ".yml")
_TYPE_NAMES = {
    "object": "a group of settings",
    "array": "a list",
    "string": "text (quote it if YAML reads it as something else)",
    "number": "a number",
    "integer": "a whole number",
    "boolean": "true or false",
}


class ConfigError(Exception):
    """The configuration cannot be used. ``problems`` lists every reason found."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = list(problems)
        super().__init__("\n".join(self.problems))


@dataclass(frozen=True)
class ServiceConfig:
    enabled: bool
    include: Sequence[Match] = ()
    exclude: Sequence[Match] = ()
    alarms: Mapping[str, Any] = field(default_factory=dict)
    custom_alarms: Mapping[str, Any] = field(default_factory=dict)
    overrides: Sequence[Mapping[str, Any]] = ()
    notify: Mapping[Severity, Sequence[str]] = field(default_factory=dict)
    reports: Sequence[str] = ()


@dataclass(frozen=True)
class Config:
    regions: Sequence[str]
    alarm_prefix: str
    refresh_schedule: str
    max_deletions_per_run: int
    dry_run: bool
    delete_obsolete: bool
    skip: Sequence[Match]
    channels: Mapping[str, Mapping[str, str]]
    services: Mapping[str, ServiceConfig]


class _Loader(yaml.SafeLoader):
    """Safe YAML that also rejects repeated keys, which YAML would silently drop."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen = set()
        for key_node, _ in node.value:
            if key_node.value in seen:
                raise yaml.MarkedYAMLError(
                    problem=f"'{key_node.value}' appears twice", problem_mark=key_node.start_mark
                )
            seen.add(key_node.value)
        return super().construct_mapping(node, deep)


def load_directory(path: Path) -> Config:
    """Load every YAML file in a directory."""
    return parse({p.name: p.read_text() for p in sorted(path.iterdir()) if p.suffix in _SUFFIXES})


def parse(sources: Mapping[str, str]) -> Config:
    """Build the configuration from file names and their text, or raise ConfigError."""
    problems: list[str] = []
    documents: dict[str, tuple[str, Any]] = {}
    for filename, text in sources.items():
        name = filename.rsplit(".", 1)[0]
        if name in documents:
            problems.append(f"{filename}: '{name}' is already configured in {documents[name][0]}")
            continue
        schema = _schema(name)
        if not schema.is_file():
            problems.append(f"{filename}: AutoAlarms has no service called '{name}'")
            continue
        try:
            document = yaml.load(text, Loader=_Loader)
        except yaml.MarkedYAMLError as error:
            line = f" line {error.problem_mark.line + 1}" if error.problem_mark else ""
            problems.append(f"{filename}{line}: {error.problem}")
            continue
        documents[name] = (filename, document)
        validator = Draft202012Validator(json.loads(schema.read_text()))
        problems += [
            f"{filename}: {_where(e)}{_explain(e)}"
            for e in sorted(validator.iter_errors(document), key=lambda e: list(map(str, e.path)))
        ]
    if GLOBAL_FILE not in documents and not problems:
        problems.append(f"{GLOBAL_FILE}.yaml is missing")
    if not problems:
        problems += _cross_check(documents)
    if problems:
        raise ConfigError(problems)
    return _build({name: document for name, (_, document) in documents.items()})


def _where(error: ValidationError) -> str:
    path = ""
    for part in error.absolute_path:
        path += f"[{part}]" if isinstance(part, int) else f".{part}" if path else str(part)
    return f"{path}: " if path else ""


def _explain(error: ValidationError) -> str:
    rule: Any = error.validator
    value: Any = error.validator_value
    schema: Any = error.schema
    instance: Any = error.instance
    if rule == "additionalProperties":
        known = list(schema.get("properties", {}))
        unknown = [str(key) for key in instance if key not in known]
        hints = [_unknown_setting(key, known) for key in unknown]
        return "; ".join(hints)
    if rule == "required":
        missing = [key for key in value if key not in instance]
        return f"missing {_quoted(missing)}"
    if rule == "type":
        return f"must be {_TYPE_NAMES.get(value, value)}"
    if rule in ("enum", "const"):
        return f"must be {_quoted(value if rule == 'enum' else [value], ' or ')}"
    if rule in ("minProperties", "minItems", "minLength"):
        return "must not be empty"
    if rule == "minimum":
        return f"must be at least {value}"
    if rule == "uniqueItems":
        return "must not repeat a value"
    if rule == "anyOf":
        return f"needs {_quoted([key for option in value for key in option['required']], ' or ')}"
    if rule == "oneOf":
        return _explain_channel(error)
    description = schema.get("description")
    return f"not in the expected form. {description}" if description else "has an invalid format"


def _explain_channel(error: ValidationError) -> str:
    """Report only the problems of the channel type the user chose."""
    channel: Any = error.instance
    options: dict[Any, list[ValidationError]] = {}
    for problem in error.context or ():
        options.setdefault(problem.schema_path[0], []).append(problem)
    for found in options.values():
        if not any(p.validator == "const" for p in found) and "type" in channel:
            return "; ".join(f"{'.'.join(map(str, p.path))} {_explain(p)}".strip() for p in found)
    return "needs a type: " + _quoted(["teams", "slack", "discord", "telegram"], " or ")


def _unknown_setting(key: str, known: Sequence[str]) -> str:
    close = get_close_matches(key, known, n=1)
    return f"unknown setting '{key}'" + (f", did you mean '{close[0]}'?" if close else "")


def _quoted(values: Sequence[Any], separator: str = ", ") -> str:
    return separator.join(f"'{v}'" for v in values)


def _cross_check(documents: Mapping[str, tuple[str, Any]]) -> Iterator[str]:
    """Checks that span fields or files, which a schema cannot express."""
    channels = documents[GLOBAL_FILE][1].get("channels", {})
    for name, (filename, document) in documents.items():
        for severity, chosen in document.get("notify", {}).items():
            for index, channel in enumerate(chosen):
                if channel not in channels:
                    known = _quoted(sorted(channels)) or "none"
                    yield (
                        f"{filename}: notify.{severity}[{index}]: "
                        f"not a defined channel (defined: {known})"
                    )
        if name == GLOBAL_FILE:
            continue
        defined = document.get("custom_alarms", {})
        for alarm in sorted(_built_in_ids(name) & set(defined)):
            yield f"{filename}: custom_alarms.{alarm}: this name belongs to a built-in alarm"
        for index, override in enumerate(document.get("overrides", ())):
            for alarm in override.get("custom_alarms", {}):
                if alarm not in defined:
                    yield (
                        f"{filename}: overrides[{index}].custom_alarms.{alarm}: "
                        "define this alarm in custom_alarms first"
                    )


def _routing(notify: Mapping[str, Sequence[str]]) -> dict[str, Any]:
    routes = {s: notify[s] for s in Severity if s in notify}
    return {
        "notify": routes,
        "reports": notify.get("reports", routes.get(Severity.WARNING, ())),
    }


def _definitions(service: str) -> dict[str, Any]:
    definitions: dict[str, Any] = json.loads(_schema(service).read_text())["$defs"]
    return definitions


def _unless_asked(service: str, document: Mapping[str, Any]) -> list[Match]:
    """What a service leaves out by default. Members of a group come and go; the group stays."""
    if service == "ec2" and not document.get("include_group_members", False):
        return [{"group_member": ["yes"]}]
    return []


def _built_in_ids(service: str) -> set[str]:
    return set(_definitions(service)["rules"]["properties"])


def _default_level(service: str) -> str:
    return str(_definitions(service)["custom"]["properties"]["level"]["default"])


def _schema(name: str) -> Traversable:
    return files("autoalarms").joinpath("schemas", f"{name}.schema.json")


def _build(documents: dict[str, Any]) -> Config:
    top = documents.pop(GLOBAL_FILE)
    safety = top.get("safety", {})
    reconcile = top.get("reconcile", {})
    routes = top.get("notify", {})
    return Config(
        regions=top["regions"],
        alarm_prefix=top.get("alarm_prefix", "autoalarms"),
        refresh_schedule=top.get("refresh", {}).get("schedule", "cron(0 3 ? * SUN *)"),
        max_deletions_per_run=safety.get("max_deletions_per_run", 50),
        dry_run=safety.get("dry_run", False),
        delete_obsolete=reconcile.get("obsolete_alarms", "report") == "delete",
        skip=reconcile.get("skip", ()),
        channels=top.get("channels", {}),
        services={
            name: ServiceConfig(
                enabled=doc["enabled"],
                include=doc.get("select", {}).get("include", ()),
                exclude=[*doc.get("select", {}).get("exclude", ()), *_unless_asked(name, doc)],
                alarms=doc.get("alarms", {}),
                custom_alarms={
                    alarm: {"level": _default_level(name), **settings}
                    for alarm, settings in doc.get("custom_alarms", {}).items()
                },
                overrides=doc.get("overrides", ()),
                **_routing({**routes, **doc.get("notify", {})}),
            )
            for name, doc in documents.items()
        },
    )
