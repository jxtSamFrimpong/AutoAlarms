import boto3
import moto_gaps
import pytest
from moto import mock_aws

from autoalarms.core.models import Target
from autoalarms.providers.aws.alarms import CloudWatchAlarms
from autoalarms.providers.aws.clients import Clients

moto_gaps.fill()

HOME = Target("123456789012", "eu-west-1")


class Calls(list):
    """Names of the AWS operations called, oldest first."""

    @property
    def writes(self):
        return [c for c in self if c in ("PutMetricAlarm", "DeleteAlarms")]


@pytest.fixture
def aws(monkeypatch):
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(name, "testing")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    moto_gaps.SERVERLESS_CACHES.clear()
    with mock_aws():
        yield boto3.Session()


@pytest.fixture
def calls(aws):
    seen = Calls()
    aws.events.register("before-call.*", lambda model, **_: seen.append(model.name))
    return seen


@pytest.fixture
def store(aws, calls):
    return CloudWatchAlarms(Clients(HOME.account, aws))


@pytest.fixture
def cloudwatch(aws):
    return aws.client("cloudwatch", region_name=HOME.region)
