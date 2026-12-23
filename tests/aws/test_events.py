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
        ("msk_cluster_created", [Job("msk", HOME)]),
        ("tag_change_msk", [Job("msk", HOME)]),
        ("elasticache_group_modified", [Job("elasticache", HOME)]),
        ("schedule", ALL),
        ("config_uploaded", ALL),
    ],
)
def test_events_become_jobs(event, expected):
    assert jobs(event) == expected


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ({"source": "aws.elasticache", "detail-type": "Cache Created"}, 1),
        ({"source": "aws.elasticache", "detail-type": "Snapshot Created"}, 0),
        ({"source": "aws.tag", "resources": ["arn:aws:elasticache:R:A:replicationgroup:shop"]}, 1),
        ({"source": "aws.tag", "resources": ["arn:aws:elasticache:R:A:snapshot:shop"]}, 0),
    ],
)
def test_elasticache_news_and_tags(event, expected):
    text = json.dumps({**event, "account": ACCOUNT, "region": "eu-west-1"})
    event = json.loads(text.replace(":R:A:", f":eu-west-1:{ACCOUNT}:"))
    assert jobs_from(event, ACCOUNT, ["eu-west-1"], []) == [Job("elasticache", HOME)] * expected


def test_a_refused_msk_call_is_ignored():
    event = json.loads((EVENTS / "msk_cluster_created.json").read_text())
    event["detail"]["errorCode"] = "ConflictException"
    assert jobs_from(event, ACCOUNT, ["eu-west-1"], ["msk"]) == []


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
        {"source": "aws.kafka", "detail": {"eventName": "ListClustersV2"}},
        {"source": "aws.tag", "resources": ["arn:aws:kafka:eu-west-1:123456789012:topic/x"]},
        {"source": "aws.tag", "resources": ["arn:aws:rds:eu-west-1:123456789012:snapshot:x"]},
    ],
)
def test_odd_events_are_ignored(event):
    assert jobs_from(event, ACCOUNT, ["eu-west-1"], ["rds"]) == []
