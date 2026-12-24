"""Summarise AutoAlarms logs without account numbers or resource names, to share with others.

aws logs tail /aws/lambda/autoalarms --since 1h --format short | python scripts/summary.py
"""

import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from typing import Any

ALARMS = ("created", "updated", "deleted", "obsolete", "skipped")


def summarise(lines: Iterable[str]) -> str:
    alarms: dict[tuple[str, str], set[str]] = defaultdict(set)
    problems: Counter[str] = Counter()
    other: Counter[str] = Counter()
    runs: Counter[str] = Counter()
    names: dict[str, str] = {}
    dry = False
    for line in lines:
        entry = _entry(line)
        if entry is None:
            if re.search(r"ERROR|WARN|Traceback|Error:|Task timed out|refused", line):
                other[line.strip()] += 1
            continue
        service, report = entry["job"]["service"], entry["report"]
        runs[service] += 1
        dry = dry or bool(report.get("dry_run"))
        for what in ALARMS:
            for alarm in report.get(what, ()):
                alarms[service, what].add(alarm)
                _remember(alarm, names)
        for kind, name in _keys(report.get("not_ready", ())):
            names.setdefault(name, f"<{kind} {len(names) + 1}>")
        problems.update(report.get("problems", ()))
    return "\n".join(_lines(alarms, problems, other, runs, names, dry))


def _entry(line: str) -> dict[str, Any] | None:
    start = line.find('{"job":')
    if start < 0:
        return None
    try:
        found, _ = json.JSONDecoder().raw_decode(line[start:])
    except ValueError:
        return None
    return found if isinstance(found, dict) and "report" in found else None


def _keys(listed: Iterable[dict[str, str]]) -> Iterator[tuple[str, str]]:
    return ((key["kind"], key["name"]) for key in listed)


def _remember(alarm: str, names: dict[str, str]) -> None:
    # prefix/service/kind/NAME/rule/severity, where NAME may hold slashes and a disk
    parts = alarm.split("/")
    if len(parts) >= 6:
        name = "/".join(parts[3:-2]).split("/disk:")[0]
        names.setdefault(name, f"<{parts[2]} {len(names) + 1}>")


def _lines(
    alarms: dict[tuple[str, str], set[str]],
    problems: Counter[str],
    other: Counter[str],
    runs: Counter[str],
    names: dict[str, str],
    dry: bool,
) -> Iterator[str]:
    yield "Dry run: nothing was changed." if dry else "Not a dry run."
    for service, count in sorted(runs.items()):
        yield f"\n{service}: {count} runs"
        for what in ALARMS:
            found = alarms.get((service, what))
            if found:
                rules = Counter("/".join(alarm.split("/")[-2:]) for alarm in found)
                listed = ", ".join(f"{rule} {n}" for rule, n in sorted(rules.items()))
                yield f"  {what}: {len(found)} ({listed})"
    for title, texts in (("Problems", problems), ("Other warnings and errors", other)):
        if texts:
            yield f"\n{title}:"
            yield from sorted({f"  {n} x {_hide(text, names)}" for text, n in texts.items()})
    yield "\nRead this before sharing it: a name in an unusual place may have been missed."


def _hide(text: str, names: dict[str, str]) -> str:
    for name in sorted(names, key=len, reverse=True):
        text = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", names[name], text)
    text = re.sub(r"\bi-[0-9a-f]{8,17}\b", "<instance>", text)
    return re.sub(r"\b\d{12}\b", "<account>", text)


if __name__ == "__main__":
    print(summarise(sys.stdin))
