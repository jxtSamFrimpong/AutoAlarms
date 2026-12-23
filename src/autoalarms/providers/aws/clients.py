"""The only place that creates AWS clients, so every call is tied to an account and region."""

from typing import Any

import boto3
from botocore.config import Config

from autoalarms.core.models import Target

_CONFIG = Config(retries={"mode": "standard", "max_attempts": 8})


class Clients:
    def __init__(self, account: str, session: boto3.Session | None = None) -> None:
        self._account = account
        self._session = session or boto3.Session()
        self._cache: dict[tuple[str, Target], Any] = {}

    def get(self, service: str, target: Target) -> Any:
        """Return a client for one AWS service in the target's region."""
        if target.account != self._account:
            raise ValueError(f"account {target.account} is not the one AutoAlarms runs in")
        key = (service, target)
        if key not in self._cache:
            self._cache[key] = self._session.client(
                service, region_name=target.region, config=_CONFIG
            )
        return self._cache[key]
