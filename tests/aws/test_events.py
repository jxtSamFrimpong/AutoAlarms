import json
from pathlib import Path

import pytest

from autoalarms.core.jobs import Job
from autoalarms.core.models import ResourceKey, Target
from autoalarms.providers.aws.events import jobs_from

EVENTS = Path(__file__).parents[1] / "fixtures/events"
ACCOUNT = "123456789012"
HOME = Target(ACCOUNT, "eu-west-1")
SHOP = [Job("rds", HOME, ResourceKey("instance", "shop"), follow=True)]
ALL = [Job("rds", HOME), Job("rds", Target(ACCOUNT, "us-east-1"))]


def jobs(name, account=ACCOUNT, regions=("eu-west-1", "us-east-1")):
    event = json.loads((EVENTS / f"{name}.json").read_text())
    return jobs_from(event, account, regions, ["rds"])


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ("rds_instance_created", SHOP),
        ("rds_instance_stopped", []),
        ("rds_cluster_created", [Job("rds", HOME, ResourceKey("cluster", "c"), follow=True)]),
        ("tag_change", SHOP),
        ("tag_change_ec2", []),
        ("tags_added_via_cloudtrail", SHOP),
        ("schedule", ALL),
        ("config_uploaded", ALL),
    ],
)
def test_events_become_jobs(event, expected):
    assert jobs(event) == expected


def test_other_accounts_and_regions_are_ignored():
    assert jobs("rds_instance_created", account="999999999999") == []
    assert jobs("rds_instance_created", regions=["us-east-1"]) == []


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"source": "aws.rds", "detail": None},
        {"source": "aws.rds", "detail": {"EventID": "RDS-EVENT-0005"}},
        {"source": "aws.rds", "detail": {"eventName": "AddTagsToResource"}},
        {"source": "aws.tag", "resources": ["arn:aws:rds:eu-west-1:123456789012:snapshot:x"]},
    ],
)
def test_odd_events_are_ignored(event):
    assert jobs_from(event, ACCOUNT, ["eu-west-1"], ["rds"]) == []
