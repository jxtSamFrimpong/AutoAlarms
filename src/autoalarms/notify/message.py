"""What to say, independent of where it is said."""

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from enum import StrEnum

_MARK = "autoalarms-message"


class Tone(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"
    GOOD = "good"


@dataclass(frozen=True)
class Message:
    title: str
    tone: Tone
    text: str = ""
    facts: Sequence[tuple[str, str]] = ()
    link: str = ""


@dataclass(frozen=True)
class Delivery:
    """One message for one channel, so that each channel is retried on its own."""

    channel: str
    message: Message

    def dump(self) -> str:
        return json.dumps({_MARK: 1, **asdict(self)})


def load(data: object) -> Delivery | None:
    """Read a decoded queue message. None if it is not one of ours."""
    if not isinstance(data, dict) or data.get(_MARK) != 1:
        return None
    message = data["message"]
    return Delivery(
        data["channel"],
        Message(
            title=message["title"],
            tone=Tone(message["tone"]),
            text=message["text"],
            facts=tuple((name, value) for name, value in message["facts"]),
            link=message["link"],
        ),
    )
