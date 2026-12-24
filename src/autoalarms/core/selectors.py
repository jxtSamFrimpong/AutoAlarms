"""Decide which resources a service configuration covers."""

from collections.abc import Iterable, Mapping, Sequence
from fnmatch import fnmatchcase
from typing import Any

from autoalarms.core.models import Resource

OPT_OUT_TAG = "autoalarms"
OPT_OUT_VALUE = "ignore"

Match = Mapping[str, Any]
Tags = Mapping[str, str]


def _any_pattern(value: str, patterns: Iterable[str]) -> bool:
    # fnmatch also gives "[" a meaning, which the config format does not.
    return any(fnmatchcase(value, p.replace("[", "[[]")) for p in patterns)


def matches(match: Match, resource: Resource) -> bool:
    """True if the resource meets every condition in one match entry."""
    for condition, wanted in match.items():
        if condition == "name":
            names = (resource.name, resource.parent, resource.label)
            met = any(_any_pattern(n, wanted) for n in names if n)
        elif condition == "regions":
            met = resource.target.region in wanted
        elif condition == "tags":
            met = _all_keys(resource.tags, wanted)
        else:
            met = resource.attributes.get(condition) in wanted
        if not met:
            return False
    return True


def skips(match: Match, name: str, metric: str, dimensions: Tags, tags: Tags) -> bool:
    """True if an alarm meets every condition in one skip entry."""
    return (
        _any_pattern(name, match.get("name", ("*",)))
        and _any_pattern(metric, match.get("metrics", ("*",)))
        and _all_keys(dimensions, match.get("dimensions", {}))
        and _all_keys(tags, match.get("tags", {}))
    )


def _all_keys(actual: Tags, wanted: Mapping[str, Iterable[str]]) -> bool:
    return all(key in actual and _any_pattern(actual[key], p) for key, p in wanted.items())


def is_covered(include: Sequence[Match], exclude: Sequence[Match], resource: Resource) -> bool:
    """Apply the opt-out tag, then exclude, then include. An empty include covers everything."""
    if resource.tags.get(OPT_OUT_TAG) == OPT_OUT_VALUE:
        return False
    if any(matches(m, resource) for m in exclude):
        return False
    return not include or any(matches(m, resource) for m in include)
