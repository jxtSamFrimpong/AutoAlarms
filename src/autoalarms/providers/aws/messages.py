"""Write messages about alarms and about AutoAlarms' own work."""

import re
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import quote

from autoalarms.core.jobs import Job
from autoalarms.core.models import Severity
from autoalarms.core.reconcile import Report
from autoalarms.notify.message import Message, Tone

_LISTED = 10


def _named(name: str, description: str) -> str:
    """``web (i-0abc)`` instead of ``i-0abc``, if that is how the description starts."""
    who = re.match(r"(.+? \(([^()]+)\)): ", description)
    if who and (name + "/").startswith(who[2] + "/"):
        return who[1] + name.removeprefix(who[2])
    return name


def about_alarm(event: Mapping[str, Any], prefix: str) -> tuple[str, Severity, Message] | None:
    """The service, severity and message for an alarm that fired or recovered.

    None if the alarm is not ours, is muted, or did something nobody needs to hear about.
    """
    if event.get("detail-type") != "CloudWatch Alarm State Change":
        return None
    detail = event["detail"]
    parts = detail["alarmName"].split("/")
    if parts[0] != prefix or len(parts) < 6 or detail.get("muteDetail"):
        return None
    now, before = detail["state"]["value"], detail.get("previousState", {}).get("value")
    fired = now == "ALARM"
    if not fired and (now, before) != ("OK", "ALARM"):
        return None

    service, kind, name = parts[1], parts[2], "/".join(parts[3:-2])
    rule, severity = parts[-2], Severity(parts[-1])
    region = event["region"]
    description = detail.get("configuration", {}).get("description", "")
    title = f"{_named(name, description)}: {rule} {'alarm' if fired else 'is back to normal'}"
    text = [description] if fired else []
    text.append(detail["state"].get("reason", ""))
    message = Message(
        title=title,
        tone=Tone(severity.value) if fired else Tone.GOOD,
        text="\n\n".join(t for t in text if t),
        facts=(
            ("Resource", f"{service} {kind} {name}"),
            ("Severity", severity.value),
            # arn:aws:cloudwatch:eu-west-1:123456789012:alarm:NAME
            ("Account", event["resources"][0].split(":")[4]),
            ("Region", region),
        ),
        link=_console(region, detail["alarmName"]),
    )
    return service, severity, message


def about_run(job: Job, report: Report) -> Message | None:
    """What people should know about a run. None if nothing needs their attention."""
    if not (report.obsolete or report.deleted or report.problems):
        return None
    sections = []
    if report.problems:
        sections.append(_section("Problems", report.problems))
    if report.obsolete:
        sections.append(_section("Obsolete alarms, left in place", report.obsolete))
    if report.deleted:
        would = "Would delete (dry run)" if report.dry_run else "Deleted obsolete alarms"
        sections.append(_section(would, report.deleted))
    scope = f"{job.only.kind} {job.only.name}" if job.only else "all resources"
    return Message(
        title=f"AutoAlarms report: {job.service}, {scope}",
        tone=Tone.WARNING if report.problems or report.obsolete else Tone.GOOD,
        text="\n\n".join(sections),
        facts=(("Account", job.target.account), ("Region", job.target.region)),
    )


def _section(title: str, items: Sequence[str]) -> str:
    lines = [f"{title} ({len(items)}):", *(f"- {item}" for item in items[:_LISTED])]
    if len(items) > _LISTED:
        lines.append(f"- and {len(items) - _LISTED} more, listed in the log")
    return "\n".join(lines)


def _console(region: str, alarm: str) -> str:
    if region.startswith(("cn-", "us-gov-", "us-iso", "eusc-")):
        return ""  # These have consoles of their own.
    name = quote(alarm, safe="")
    return f"https://{region}.console.aws.amazon.com/cloudwatch/home?region={region}#alarmsV2:alarm/{name}"
