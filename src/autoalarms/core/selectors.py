"""Decide which resources a service configuration covers."""

from collections.abc import Iterable, Mapping, Sequence
from fnmatch import fnmatchcase
from typing import Any

from autoalarms.core.models import Resource

OPT_OUT_TAG = "autoalarms"
OPT_OUT_VALUE = "ignore"

Match = Mapping[str, Any]


def _any_pattern(value: str, patterns: Iterable[str]) -> bool:
    # fnmatch also gives "[" a meaning, which the config format does not.
    return any(fnmatchcase(value, p.replace("[", "[[]")) for p in patterns)


def matches(match: Match, resource: Resource) -> bool:
    """True if the resource meets every condition in one match entry."""
    for condition, wanted in match.items():
        if condition == "name":
            met = _any_pattern(resource.name, wanted)
        elif condition == "regions":
            met = resource.target.region in wanted
        elif condition == "tags":
            met = all(
                key in resource.tags and _any_pattern(resource.tags[key], patterns)
                for key, patterns in wanted.items()
            )
        else:
            met = resource.attributes.get(condition) in wanted
        if not met:
            return False
    return True


def is_covered(include: Sequence[Match], exclude: Sequence[Match], resource: Resource) -> bool:
    """Apply the opt-out tag, then exclude, then include. An empty include covers everything."""
    if resource.tags.get(OPT_OUT_TAG) == OPT_OUT_VALUE:
        return False
    if any(matches(m, resource) for m in exclude):
        return False
    return not include or any(matches(m, resource) for m in include)
