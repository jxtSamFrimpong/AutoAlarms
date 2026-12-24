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
INSTANCE = ResourceKey("instance", "i-1234567890abcdef0")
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
        ("tag_change_volume", []),
        ("tags_added_via_cloudtrail", SHOP),
        ("msk_cluster_created", [Job("msk", HOME)]),
        ("tag_change_msk", [Job("msk", HOME)]),
        ("elasticache_group_modified", [Job("elasticache", HOME)]),
        ("opensearch_domain_updated", [Job("opensearch", HOME)]),
        ("ec2_instance_running", [Job("ec2", HOME, INSTANCE)]),
        ("tag_change_ec2", [Job("ec2", HOME, INSTANCE)]),
        ("ec2_group_updated", [Job("ec2", HOME, ResourceKey("group", "shop"))]),
        ("schedule", ALL),
        ("config_uploaded", ALL),
    ],
)
def test_events_become_jobs(event, expected):
    assert jobs(event) == expected


DELETED = {
    "eventName": "DeleteAutoScalingGroup",
    "requestParameters": {"autoScalingGroupName": "a"},
}
TWO_TAGS = [{"resourceId": name, "key": "env"} for name in ("a", "b", "a")]
UPDATED = "Amazon OpenSearch Service Domain Update Notification"


@pytest.mark.parametrize(
    ("event", "service"),
    [
        ({"source": "aws.elasticache", "detail-type": "Cache Created"}, "elasticache"),
        ({"source": "aws.elasticache", "detail-type": "Snapshot Created"}, None),
        ({"source": "aws.elasticache", "detail-type": UPDATED}, None),
        ({"source": "aws.es", "detail-type": UPDATED}, "opensearch"),
        ({"source": "aws.es", "detail-type": "Domain Error Notification"}, None),
        ({"source": "aws.tag", "resources": ["elasticache:R:A:replicationgroup:x"]}, "elasticache"),
        ({"source": "aws.tag", "resources": ["elasticache:R:A:snapshot:x"]}, None),
        ({"source": "aws.tag", "resources": ["es:R:A:domain/logs"]}, "opensearch"),
    ],
)
def test_announcements_and_tags_of_regional_services(event, service):
    event = {**event, "account": ACCOUNT, "region": "eu-west-1"}
    arns = [r.replace(":R:A:", f":eu-west-1:{ACCOUNT}:") for r in event.get("resources", ())]
    event["resources"] = [f"arn:aws:{arn}" for arn in arns]
    expected = [Job(service, HOME)] if service else []
    assert jobs_from(event, ACCOUNT, ["eu-west-1"], []) == expected


@pytest.mark.parametrize(
    ("detail", "groups"),
    [
        ({"eventName": "CreateOrUpdateTags", "requestParameters": {"tags": TWO_TAGS}}, ["a", "b"]),
        ({**DELETED, "errorCode": "AccessDenied"}, []),
        (DELETED, ["a"]),
        ({**DELETED, "eventName": "SetDesiredCapacity"}, []),
        ({"eventName": "UpdateAutoScalingGroup", "requestParameters": None}, []),
    ],
)
def test_calls_about_groups(detail, groups):
    event = {"source": "aws.autoscaling", "account": ACCOUNT, "region": "eu-west-1"}
    jobs = jobs_from({**event, "detail": detail}, ACCOUNT, ["eu-west-1"], [])
    assert [j.only.name for j in jobs] == groups


@pytest.mark.parametrize("state", ["pending", "stopping", "stopped"])
def test_states_that_change_no_alarm(state):
    event = json.loads((EVENTS / "ec2_instance_running.json").read_text())
    event["detail"]["state"] = state
    assert jobs_from(event, ACCOUNT, ["eu-west-1"], []) == []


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
