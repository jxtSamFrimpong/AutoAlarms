"""Fill in what moto does not emulate, for every AWS session in this process."""

from types import SimpleNamespace

from botocore.session import Session

SERVERLESS_CACHES = []
"""What DescribeServerlessCaches returns."""

_create = Session.create_client


def _create_client(self, *args, **kwargs):
    client = _create(self, *args, **kwargs)
    if client.meta.service_model.service_name == "elasticache":
        client.meta.events.register(
            "before-call.elasticache.DescribeServerlessCaches",
            lambda **_: (SimpleNamespace(status_code=200), {"ServerlessCaches": SERVERLESS_CACHES}),
        )
    return client


def fill():
    Session.create_client = _create_client
