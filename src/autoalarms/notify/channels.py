"""Teams, Slack, Discord and Telegram.

A webhook URL is a secret, and Telegram puts its token in the URL. No error raised here may
contain either, not even through a chained exception.
"""

import html
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from autoalarms.notify.message import Message, Tone

_TIMEOUT = 10
_ICONS = {Tone.CRITICAL: "🔴", Tone.WARNING: "🟠", Tone.GOOD: "🟢"}
_COLOURS = {Tone.CRITICAL: "D32F2F", Tone.WARNING: "F57C00", Tone.GOOD: "388E3C"}
_TEAMS_COLOURS = {Tone.CRITICAL: "Attention", Tone.WARNING: "Warning", Tone.GOOD: "Good"}
_LONGEST = 1500
"""Longest text sent, well inside every channel's limit."""


class DeliveryError(Exception):
    """The message was not delivered. ``temporary`` says whether trying again may help."""

    def __init__(self, reason: str, temporary: bool) -> None:
        super().__init__(reason)
        self.temporary = temporary


def send(kind: str, settings: Mapping[str, str], message: Message) -> None:
    """Deliver a message. ``settings`` holds the channel's fields with secrets filled in."""
    if kind == "telegram":
        token = settings["bot_token"].strip()
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": settings["chat_id"], **_telegram(message)}
    else:
        url = settings["webhook"].strip()
        payload = _WEBHOOKS[kind](message)
    if not url.startswith("https://"):
        raise DeliveryError("the stored webhook is not an https URL", temporary=False)
    post(url, payload)


def post(url: str, payload: Mapping[str, Any]) -> None:
    problem: DeliveryError
    try:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "autoalarms"},
        )
        with urllib.request.urlopen(request, timeout=_TIMEOUT):
            return
    except urllib.error.HTTPError as error:
        error.close()
        problem = DeliveryError(
            f"the service answered {error.code}", temporary=error.code == 429 or error.code >= 500
        )
    except OSError as error:
        problem = DeliveryError(f"could not connect ({type(error).__name__})", temporary=True)
    except Exception as error:
        problem = DeliveryError(f"could not send ({type(error).__name__})", temporary=False)
    # Raised out here so that the original error, which may hold the URL, is not attached.
    raise problem


def _heading(message: Message) -> str:
    return f"{_ICONS[message.tone]} {message.title}"


def _text(message: Message) -> str:
    text = message.text
    return text if len(text) <= _LONGEST else text[: _LONGEST - 1] + "…"


def _teams(message: Message) -> dict[str, Any]:
    body: list[dict[str, Any]] = [
        {
            "type": "TextBlock",
            "text": _heading(message),
            "weight": "Bolder",
            "size": "Medium",
            "color": _TEAMS_COLOURS[message.tone],
            "wrap": True,
        }
    ]
    if message.text:
        body.append({"type": "TextBlock", "text": _text(message), "wrap": True})
    if message.facts:
        facts = [{"title": name, "value": value} for name, value in message.facts]
        body.append({"type": "FactSet", "facts": facts})
    card: dict[str, Any] = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": body,
        "msteams": {"width": "Full"},
    }
    if message.link:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Open", "url": message.link}]
    return {
        "type": "message",
        "attachments": [
            {"contentType": "application/vnd.microsoft.card.adaptive", "content": card}
        ],
    }


def _slack(message: Message) -> dict[str, Any]:
    def clean(text: str) -> str:
        return html.escape(text, quote=False)

    lines = [clean(_text(message))] if message.text else []
    lines += [f"*{clean(name)}:* {clean(value)}" for name, value in message.facts]
    if message.link:
        lines.append(f"<{message.link}|Open>")
    body = {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(lines) or " "}}
    return {
        "text": clean(_heading(message)),
        "attachments": [{"color": f"#{_COLOURS[message.tone]}", "blocks": [body]}],
    }


def _discord(message: Message) -> dict[str, Any]:
    embed: dict[str, Any] = {
        "title": _heading(message)[:256],
        "description": _text(message),
        "color": int(_COLOURS[message.tone], 16),
        "fields": [{"name": n, "value": v[:1024], "inline": True} for n, v in message.facts],
    }
    if message.link:
        embed["url"] = message.link
    return {"embeds": [embed], "allowed_mentions": {"parse": []}}


def _telegram(message: Message) -> dict[str, Any]:
    lines = [f"<b>{html.escape(_heading(message))}</b>"]
    if message.text:
        lines.append(html.escape(_text(message)))
    lines += [f"<b>{html.escape(n)}:</b> {html.escape(v)}" for n, v in message.facts]
    if message.link:
        lines.append(f'<a href="{html.escape(message.link)}">Open</a>')
    return {
        "text": "\n".join(lines),
        "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": True},
    }


_WEBHOOKS: Mapping[str, Callable[[Message], dict[str, Any]]] = {
    "teams": _teams,
    "slack": _slack,
    "discord": _discord,
}
