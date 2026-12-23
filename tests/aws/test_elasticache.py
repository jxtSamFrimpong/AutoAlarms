from datetime import datetime

import moto_gaps
import pytest
from botocore.exceptions import ClientError
from conftest import HOME

from autoalarms.core.config import parse
from autoalarms.core.models import ResourceKey
from autoalarms.core.reconcile import reconcile
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.elasticache import ElastiCache
from autoalarms.providers.aws.services.elasticache_rules import DEFINITIONS, GIB, Facts

SMALL = {
    *("cpu", "memory_used", "memory_pressure", "evictions"),
    *("connections", "new_connections", "traffic_managed"),
}


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (Facts("node", "valkey", 2), SMALL),
        (Facts("node", "redis", 4), SMALL | {"engine_cpu"}),
        (Facts("node", "redis", None), SMALL | {"engine_cpu"}),
        (Facts("node", "valkey", 2, has_replicas=True), SMALL | {"replication_lag"}),
        (Facts("node", "memcached", 2), {"cpu"}),
        (Facts("serverless", "valkey"), {"throttled"}),
        (
            Facts("serverless", "memcached", storage_limit_bytes=GIB),
            {"throttled", "storage_used"},
        ),
    ],
)
def test_alarms_per_engine_and_size(facts, expected):
    assert {d.id for d in DEFINITIONS if d.applies(facts)} == expected


@pytest.mark.parametrize(
    ("engine", "vcpus", "threshold"),
    [("redis", 1, 90), ("valkey", 2, 45), ("redis", 8, 90), ("memcached", 2, 90)],
)
def test_small_nodes_are_full_when_one_core_is(engine, vcpus, threshold):
    [cpu] = [d for d in DEFINITIONS if d.id == "cpu"]
    assert cpu.default(Facts("node", engine, vcpus))[0] == threshold


@pytest.fixture
def cache(aws):
    return aws.client("elasticache", region_name=HOME.region)


@pytest.fixture
def run(aws, store):
    def go(text="", problems=0):
        config = parse(
            {
                "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n"
                "reconcile: { obsolete_alarms: delete }\n",
                "elasticache.yaml": f"version: 1\nenabled: true\n{text}",
            }
        )
        report = reconcile(config, ElastiCache(Clients(HOME.account, aws)), store, HOME)
        assert len(report.problems) == problems, report.problems
        return report

    return go


@pytest.fixture
def status(aws):
    """Pretend that things are in some other state than moto says."""
    states = {}

    def change(parsed, **_):
        for item in parsed.get("ReplicationGroups", []):
            item["Status"] = states.get(item["ReplicationGroupId"], item["Status"])
        if "ReplicationGroups" in parsed:
            left = [g for g in parsed["ReplicationGroups"] if g["Status"] != "gone"]
            parsed["ReplicationGroups"] = left
        for item in parsed.get("CacheClusters", []):
            item["CacheClusterStatus"] = states.get(
                item["CacheClusterId"], item["CacheClusterStatus"]
            )

    aws.events.register("after-call.elasticache.*", change)
    return states


def group(cache, name="shop", size="cache.r6g.xlarge", replicas=1, engine="valkey"):
    cache.create_replication_group(
        ReplicationGroupId=name,
        ReplicationGroupDescription="d",
        Engine=engine,
        CacheNodeType=size,
        NumNodeGroups=1,
        ReplicasPerNodeGroup=replicas,
        AutomaticFailoverEnabled=replicas > 0,
        Tags=[{"Key": "env", "Value": "prod"}],
    )


def cluster(cache, name, engine="redis", size="cache.t3.micro", nodes=1):
    cache.create_cache_cluster(
        CacheClusterId=name, Engine=engine, CacheNodeType=size, NumCacheNodes=nodes
    )


def serverless(name, **extra):
    moto_gaps.SERVERLESS_CACHES.append(
        {
            "ServerlessCacheName": name,
            "ARN": f"arn:aws:elasticache:eu-west-1:{HOME.account}:serverlesscache:{name}",
            "Status": "available",
            "Engine": "valkey",
            "CreateTime": datetime(2026, 1, 1),
            **extra,
        }
    )


@pytest.fixture
def tags(monkeypatch):
    """moto refuses to list tags of serverless caches. Also lets a test make listing fail."""
    failures = {}
    original = ElastiCache._tags

    def listed(self, api, arn):
        name = arn.split(":")[-1]
        if name in failures:

            class Api:
                def list_tags_for_resource(self, **_):
                    raise ClientError({"Error": {"Code": failures[name], "Message": "no"}}, "List")

            return original(self, Api(), arn)
        return {} if ":serverlesscache:" in arn else original(self, api, arn)

    monkeypatch.setattr(ElastiCache, "_tags", listed)
    return failures


def alarms(store):
    """{(resource, alarm): spec}"""
    found = {}
    for a in store.list_alarms(HOME, "autoalarms/elasticache/"):
        found[a.spec.resource.name, a.spec.name.split("/")[-2]] = a.spec
    return found


def names(store):
    return {name for name, _ in alarms(store)}


def test_every_node_of_a_group_gets_alarms(cache, run, store, calls):
    group(cache)
    run()
    found = alarms(store)
    assert names(store) == {"shop-001", "shop-002"}
    assert found["shop-002", "engine_cpu"].dimensions == {
        "CacheClusterId": "shop-002",
        "CacheNodeId": "0001",
    }
    assert found["shop-001", "replication_lag"].threshold == pytest.approx(0.05)
    pressure = found["shop-001", "memory_pressure"]
    assert pressure.inputs == {"a": "SwapUsage", "b": "FreeableMemory"}
    calls.clear()
    assert run().writes == 0
    assert calls.writes == []


def test_a_group_without_replicas_has_no_lag_alarm(cache, run, store):
    group(cache, replicas=0)
    run()
    assert names(store) == {"shop-001"}
    assert "replication_lag" not in {alarm for _, alarm in alarms(store)}


def test_single_nodes_and_memcached(cache, run, store):
    cluster(cache, "solo")
    cluster(cache, "mem", "memcached", nodes=2)
    run()
    assert names(store) == {"solo", "mem/0001", "mem/0002"}
    assert alarms(store)["solo", "cpu"].threshold == 45
    assert alarms(store)["mem/0002", "cpu"].dimensions == {
        "CacheClusterId": "mem",
        "CacheNodeId": "0002",
    }


def test_serverless_caches(run, store, tags):
    serverless("light")
    serverless("capped", CacheUsageLimits={"DataStorage": {"Maximum": 10, "Unit": "GB"}})
    run()
    found = alarms(store)
    assert set(found) == {
        ("light", "throttled"),
        ("capped", "throttled"),
        ("capped", "storage_used"),
    }
    assert found["light", "throttled"].dimensions == {"clusterId": "light"}
    assert found["capped", "storage_used"].threshold == 8 * GIB


def test_custom_alarms_reach_nodes_or_serverless_caches(cache, run, store, tags):
    serverless("light")
    cluster(cache, "solo")
    alarm = 'metric: CacheHitRate, statistic: Average, comparison: "<", threshold: 0.8'
    [problem] = run(f"custom_alarms: {{ hits: {{ {alarm} }} }}", problems=1).problems
    assert "level: serverless" in problem
    assert ("solo", "hits") in alarms(store)
    run(f"custom_alarms: {{ hits: {{ {alarm}, level: serverless }} }}")
    assert {n for n, a in alarms(store) if a == "hits"} == {"light"}


def test_names_tags_and_engines(cache, run, store):
    group(cache, "shop")
    group(cache, "shop-2", replicas=0)
    cluster(cache, "solo")

    def covered(include):
        run(f"select: {{ include: [{include}] }}")
        return names(store)

    assert covered('{ name: ["shop"] }') == {"shop-001", "shop-002"}
    assert covered('{ name: ["shop-002"] }') == {"shop-002"}
    assert covered("{ tags: { env: [prod] } }") == {"shop-001", "shop-002", "shop-2-001"}
    assert covered("{ engine: [redis] }") == {"solo"}


def test_from_creation_to_deletion(cache, run, store, status):
    group(cache)
    status["shop"] = "creating"
    assert [k.name for k in run().not_ready] == ["shop-001", "shop-002"]
    assert names(store) == set()
    status["shop"] = "available"
    assert run().created
    status["shop"] = "modifying"
    report = run()
    assert (report.writes, len(report.not_ready)) == (0, 2)  # kept up to date, and checked again
    status["shop"] = "deleting"
    assert (report := run()).not_ready
    assert report.writes == 0
    status["shop"] = "gone"  # moto never finishes deleting
    run()
    assert names(store) == set()


def test_a_group_being_created_may_not_list_its_nodes_yet(cache, run, aws, status):
    group(cache)
    status["shop"] = "creating"

    def hide(parsed, **_):
        for item in parsed.get("ReplicationGroups", []):
            item.pop("NodeGroups", None)
            item.pop("MemberClusters", None)

    aws.events.register("after-call.elasticache.*", hide)
    assert run().not_ready == [ResourceKey("node", "shop")]


def test_what_never_worked_is_left_out(cache, run, store, status):
    group(cache)
    status["shop"] = "create-failed"
    assert (run().not_ready, names(store)) == ([], set())


@pytest.mark.parametrize("code", ["InvalidReplicationGroupState", "ReplicationGroupNotFoundFault"])
def test_alarms_stay_while_tags_cannot_be_read(cache, run, store, tags, code):
    group(cache)
    text = "select: { include: [{ tags: { env: [prod] } }] }"
    run(text)
    tags["shop"] = code
    report = run(text)
    assert (report.writes, len(report.not_ready)) == (0, 2)
    assert names(store) == {"shop-001", "shop-002"}


def test_a_refused_call_changes_nothing(cache, run, store, tags):
    group(cache)
    run()
    tags["shop"] = "Throttling"
    report = run(problems=1)
    assert (report.writes, report.retry) == (0, True)


def test_one_resource_alone(cache, aws):
    cluster(cache, "solo")
    service = ElastiCache(Clients(HOME.account, aws))
    assert service.get_resource(HOME, ResourceKey("node", "solo")).name == "solo"
    assert service.get_resource(HOME, ResourceKey("node", "none")) is None
    assert service.related(HOME, ResourceKey("node", "solo")) == ()
