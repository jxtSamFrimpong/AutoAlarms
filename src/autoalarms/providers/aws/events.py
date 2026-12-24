"""Turn AWS events into jobs.

Events only say where to look. What to do is always decided by comparing alarms with resources, so a
missed, repeated or late event can never cause a wrong change.
"""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from autoalarms.core.jobs import Job
from autoalarms.core.models import ResourceKey, Target

RDS_EVENT_IDS = frozenset(
    {
        "RDS-EVENT-0005",  # instance created
        "RDS-EVENT-0003",  # instance deleted
        "RDS-EVENT-0014",  # instance class changed
        "RDS-EVENT-0017",  # storage changed
        "RDS-EVENT-0218",  # storage changed by autoscaling
        "RDS-EVENT-0092",  # parameter group changed
        "RDS-EVENT-0170",  # cluster created
        "RDS-EVENT-0171",  # cluster deleted
    }
)
MSK_CALLS = frozenset(
    {
        *("CreateCluster", "CreateClusterV2", "DeleteCluster"),
        *("UpdateBrokerCount", "UpdateBrokerType", "UpdateMonitoring", "UpdateSecurity"),
        *("TagResource", "UntagResource"),
    }
)
ELASTICACHE_CALLS = frozenset(
    {
        *("CreateCacheCluster", "DeleteCacheCluster", "ModifyCacheCluster"),
        *("CreateReplicationGroup", "DeleteReplicationGroup", "ModifyReplicationGroup"),
        *("ModifyReplicationGroupShardConfiguration", "IncreaseReplicaCount"),
        *("DecreaseReplicaCount", "AddTagsToResource", "RemoveTagsFromResource"),
        *("CreateServerlessCache", "DeleteServerlessCache", "ModifyServerlessCache"),
    }
)
ELASTICACHE_NEWS = frozenset({"Cache Created", "Cache Updated", "Cache Deleted"})
OPENSEARCH_CALLS = frozenset(
    {
        *("CreateDomain", "DeleteDomain", "UpdateDomainConfig", "UpgradeDomain"),
        *("CreateElasticsearchDomain", "DeleteElasticsearchDomain"),
        *("UpdateElasticsearchDomainConfig", "UpgradeElasticsearchDomain"),
        *("AddTags", "RemoveTags"),
    }
)
OPENSEARCH_NEWS = frozenset({"Amazon OpenSearch Service Domain Update Notification"})
_REGIONAL = {
    "aws.elasticache": ("elasticache", ELASTICACHE_CALLS, ELASTICACHE_NEWS),
    "aws.es": ("opensearch", OPENSEARCH_CALLS, OPENSEARCH_NEWS),
    "aws.kafka": ("msk", MSK_CALLS, frozenset[str]()),
    "aws.kafka-cluster": ("msk", MSK_CALLS, frozenset[str]()),
}
"""Services checked a region at a time: the API calls and the announcements worth reacting to."""
_CACHE_KINDS = {"cluster", "replicationgroup", "serverlesscache"}
INSTANCE_STATES = frozenset({"running", "shutting-down", "terminated"})
"""A resized instance was stopped first, so ``running`` also covers that."""
GROUP_CALLS = frozenset(
    {
        *("CreateAutoScalingGroup", "UpdateAutoScalingGroup", "DeleteAutoScalingGroup"),
        *("EnableMetricsCollection", "DisableMetricsCollection"),
        *("CreateOrUpdateTags", "DeleteTags"),
    }
)
_RDS_KINDS = {"db": "instance", "cluster": "cluster"}


def jobs_from(
    event: Mapping[str, Any], account: str, regions: Sequence[str], services: Iterable[str]
) -> list[Job]:
    """The work an EventBridge event asks for. Empty if it does not concern us."""
    source, kind = event.get("source"), event.get("detail-type")
    detail = event.get("detail") or {}

    refresh = source == "aws.events" and kind == "Scheduled Event"
    config_changed = source == "aws.s3" and kind in ("Object Created", "Object Deleted")
    if refresh or config_changed:
        return [Job(s, Target(account, r)) for r in regions for s in services]

    if source in _REGIONAL:
        service, calls, news = _REGIONAL[source]
        called = detail.get("eventName") in calls and not detail.get("errorCode")
        if called or kind in news:
            return _known([Job(service, _origin(event))], account, regions)
        return []

    if source == "aws.autoscaling" and detail.get("eventName") in GROUP_CALLS:
        if detail.get("errorCode"):
            return []
        asked = detail.get("requestParameters") or {}
        names = {
            asked.get("autoScalingGroupName"),
            *(t.get("resourceId") for t in asked.get("tags", ())),
        }
        groups = [ResourceKey("group", n) for n in sorted(filter(None, names))]
        return _known([Job("ec2", _origin(event), g) for g in groups], account, regions)

    arns: list[str] = []
    if source == "aws.rds" and detail.get("EventID") in RDS_EVENT_IDS:
        arns = [detail.get("SourceArn", "")]
    elif source == "aws.tag" or (source == "aws.ec2" and detail.get("state") in INSTANCE_STATES):
        arns = list(event.get("resources", ()))
    elif source == "aws.rds" and detail.get("eventName") in (
        "AddTagsToResource",
        "RemoveTagsFromResource",
    ):
        # The same news through CloudTrail. Tag events for RDS are not clearly documented.
        arns = [(detail.get("requestParameters") or {}).get("resourceName", "")]
    return _known([_job(arn) for arn in arns], account, regions)


def _known(jobs: Iterable[Job | None], account: str, regions: Sequence[str]) -> list[Job]:
    return [j for j in jobs if j and j.target.account == account and j.target.region in regions]


def _origin(event: Mapping[str, Any]) -> Target:
    detail = event.get("detail") or {}
    account = detail.get("recipientAccountId") or event.get("account", "")
    return Target(account, detail.get("awsRegion") or event.get("region", ""))


def _job(arn: str) -> Job | None:
    # arn:aws:rds:eu-west-1:123456789012:db:orders
    # arn:aws:kafka:eu-west-1:123456789012:cluster/orders/0f1e...
    parts = arn.split(":", 6)
    if len(parts) == 6 and parts[2] == "kafka" and parts[5].startswith("cluster/"):
        return Job("msk", Target(parts[4], parts[3]))
    if len(parts) == 6 and parts[2] == "es" and parts[5].startswith("domain/"):
        return Job("opensearch", Target(parts[4], parts[3]))
    if len(parts) == 6 and parts[2] == "ec2" and parts[5].startswith("instance/"):
        key = ResourceKey("instance", parts[5].removeprefix("instance/"))
        return Job("ec2", Target(parts[4], parts[3]), key)
    if len(parts) == 7 and parts[2] == "elasticache" and parts[5] in _CACHE_KINDS:
        return Job("elasticache", Target(parts[4], parts[3]))
    if len(parts) != 7 or parts[2] != "rds" or parts[5] not in _RDS_KINDS:
        return None
    key = ResourceKey(_RDS_KINDS[parts[5]], parts[6])
    return Job("rds", Target(parts[4], parts[3]), key, follow=True)
