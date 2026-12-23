"""Units of work that travel through the queue."""

import json
from dataclasses import dataclass, replace

from autoalarms.core.models import ResourceKey, Target

_MARK = "autoalarms-job"
_DELAYS = (60, 120, 240, 480, 900)
MAX_CHECKS = 12
"""Checks of a resource that is not ready: a little under two hours in all."""


@dataclass(frozen=True)
class Job:
    """Reconcile a whole service in one target, or one resource of it."""

    service: str
    target: Target
    only: ResourceKey | None = None
    follow: bool = False
    """Also reconcile the resources related to this one."""
    checks: int = 0
    """How many times this resource was already found not ready."""

    def dump(self) -> str:
        return json.dumps(
            {
                _MARK: 1,
                "service": self.service,
                "account": self.target.account,
                "region": self.target.region,
                "only": [self.only.kind, self.only.name] if self.only else None,
                "follow": self.follow,
                "checks": self.checks,
            }
        )

    def check_again(self, key: ResourceKey) -> tuple["Job", int] | None:
        """The next check of a resource and the seconds to wait, or None to give up."""
        checks = self.checks + 1
        if checks > MAX_CHECKS:
            return None
        delay = _DELAYS[min(checks, len(_DELAYS)) - 1]
        return replace(self, only=key, follow=False, checks=checks), delay


def load(message: object) -> Job | None:
    """Read a decoded message. None if it is not one of ours."""
    if not isinstance(message, dict) or message.get(_MARK) != 1:
        return None
    only = message["only"]
    return Job(
        service=message["service"],
        target=Target(message["account"], message["region"]),
        only=ResourceKey(*only) if only else None,
        follow=message["follow"],
        checks=message["checks"],
    )
