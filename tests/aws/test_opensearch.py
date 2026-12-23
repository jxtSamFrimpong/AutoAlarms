import pytest
from botocore.exceptions import ClientError
from conftest import HOME

from autoalarms.core.config import parse
from autoalarms.core.models import ResourceKey
from autoalarms.core.reconcile import reconcile
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.opensearch import OpenSearch
from autoalarms.providers.aws.services.opensearch_rules import DEFINITIONS, GIB, Facts

MASTER = {"master_cpu", "master_jvm_memory", "master_old_gen_memory"}
WARM = {
    *("warm_cpu", "warm_jvm_memory", "warm_old_gen_memory"),
    *("warm_queue", "warm_failed"),
}
COLD = {"cold_queue", "cold_failed"}
KEY = {"key_disabled", "key_lost"}
DISK = {"throughput_throttled", "iops_throttled", "read_latency", "write_latency"}
BASIC = {d.id for d in DEFINITIONS} - MASTER - WARM - COLD - KEY - DISK


@pytest.mark.parametrize(
    ("facts", "extra"),
    [
        ({}, set()),
        ({"volume_gib": 100}, DISK),
        ({"masters": True}, MASTER),
        ({"warm": True}, WARM),
        ({"warm": True, "cold": True}, WARM | COLD),
        ({"encrypted": True}, KEY),
    ],
)
def test_alarms_per_feature(facts, extra):
    applied = {d.id for d in DEFINITIONS if d.applies(Facts(1, 1, **facts))}
    assert applied == BASIC | extra


@pytest.mark.parametrize(
    ("memory_gib", "nodes", "shards"),
    [(16, 1, 200), (64, 3, 2400), (256, 3, 2400)],  # AWS's own example is the second
)
def test_recommended_shards(memory_gib, nodes, shards):
    assert Facts(nodes, nodes, memory_bytes=memory_gib * GIB).recommended_shards == shards


@pytest.fixture
def search(aws):
    return aws.client("opensearch", region_name=HOME.region)


@pytest.fixture
def changes(aws):
    """Fields to change in what moto says about a domain. None removes the domain."""
    wanted = {}

    def change(parsed, **_):
        if "DomainNames" in parsed:
            kept = [d for d in parsed["DomainNames"] if wanted.get(d["DomainName"], {}) is not None]
            parsed["DomainNames"] = kept
        for domain in parsed.get("DomainStatusList", []):
            for field, value in wanted.get(domain["DomainName"], {}).items():
                if value is None:
                    domain.pop(field, None)
                else:
                    domain[field] = value

    aws.events.register("after-call.opensearch.*", change)
    return wanted


@pytest.fixture
def run(aws, store):
    def go(text="", problems=0):
        config = parse(
            {
                "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n"
                "reconcile: { obsolete_alarms: delete }\n",
                "opensearch.yaml": f"version: 1\nenabled: true\n{text}",
            }
        )
        report = reconcile(config, OpenSearch(Clients(HOME.account, aws)), store, HOME)
        assert len(report.problems) == problems, report.problems
        return report

    return go


def create(search, name="logs", nodes=3, size="r6g.large.search", disk=100, **cluster):
    disks = {"EBSEnabled": True, "VolumeType": "gp3", "VolumeSize": disk}
    search.create_domain(
        DomainName=name,
        EngineVersion="OpenSearch_2.11",
        ClusterConfig={"InstanceType": size, "InstanceCount": nodes, **cluster},
        EBSOptions=disks if disk else {"EBSEnabled": False},
        TagList=[{"Key": "env", "Value": "prod"}],
    )


def alarms(store):
    """{(domain, alarm): spec}"""
    found = {}
    for a in store.list_alarms(HOME, "autoalarms/opensearch/"):
        found[a.spec.resource.name, a.spec.name.split("/")[-2]] = a.spec
    return found


def test_thresholds_follow_the_domain(search, run, store, calls):
    create(
        search,
        DedicatedMasterEnabled=True,
        DedicatedMasterType="m6g.large.search",
        DedicatedMasterCount=3,
    )
    run()
    found = alarms(store)
    storage = found["logs", "storage_free"]
    assert storage.threshold == 25 * 1024  # a quarter of 100 GiB, in MiB
    assert storage.dimensions == {"DomainName": "logs", "ClientId": HOME.account}
    assert found["logs", "nodes"].threshold == 6
    assert found["logs", "shards"].threshold == 25 * 8 * 3
    assert found["logs", "writes_rejected"].expression == "DIFF(a)"
    assert found["logs", "server_errors"].inputs == {"a": "5xx", "b": "OpenSearchRequests"}
    assert ("logs", "master_cpu") in found
    calls.clear()
    assert run().writes == 0
    assert calls.writes == []


def test_disabled_masters_do_not_count(search, run, store, changes):
    create(search)
    changes["logs"] = {
        "ClusterConfig": {
            "InstanceType": "r6g.large.search",
            "InstanceCount": 2,
            "DedicatedMasterEnabled": False,
            "DedicatedMasterCount": 3,  # left over from before they were switched off
            "NodeOptions": [
                {"NodeType": "coordinator", "NodeConfig": {"Enabled": True, "Count": 2}},
                {"NodeType": "coordinator", "NodeConfig": {"Enabled": False, "Count": 9}},
            ],
        }
    }
    run()
    assert alarms(store)["logs", "nodes"].threshold == 4
    assert ("logs", "master_cpu") not in alarms(store)


def test_domains_without_ebs_or_with_unknown_hardware(search, run, store):
    create(search, size="zz9.large.search", disk=0)
    run()
    found = {alarm for _, alarm in alarms(store)}
    assert "cpu" in found
    assert not found & (DISK | {"storage_free", "shards"})


def test_more_domains_than_fit_in_one_call(search, run, store):
    for i in range(7):
        create(search, f"logs{i}", nodes=1)
    run("alarms: { cpu: { threshold: 70 } }")
    assert {name for name, alarm in alarms(store) if alarm == "cpu"} == {
        f"logs{i}" for i in range(7)
    }


def test_no_domains_at_all(run):
    assert run().writes == 0


def test_scaling_updates_the_thresholds(search, run, store, changes):
    create(search)
    run()
    disk = {"EBSEnabled": True, "VolumeType": "gp3", "VolumeSize": 200}
    changes["logs"] = {"EBSOptions": disk, "Processing": True}
    report = run()
    assert [n.split("/")[-2] for n in report.updated] == ["storage_free"]
    assert report.not_ready == [ResourceKey("domain", "logs")]  # still changing, so look again
    changes["logs"]["Processing"] = False
    assert (run().not_ready, alarms(store)["logs", "storage_free"].threshold) == ([], 50 * 1024)


def test_from_creation_to_deletion(search, run, store, changes):
    create(search)
    changes["logs"] = {"Processing": True, "Endpoint": None}
    assert run().not_ready
    assert alarms(store) == {}
    changes["logs"] = {"Processing": True, "Endpoint": None, "Endpoints": {"vpc": "x"}}
    assert run().created
    changes["logs"] = {"Deleted": True}
    report = run()
    assert (len(report.not_ready), report.writes) == (1, 0)
    changes["logs"] = None
    run()
    assert alarms(store) == {}


def test_choosing_domains(search, run, store, changes):
    create(search, "logs")
    create(search, "shop")
    changes["shop"] = {"EngineVersion": "Elasticsearch_7.10"}

    def covered(include):
        run(f"select: {{ include: [{include}] }}")
        return {name for name, _ in alarms(store)}

    assert covered("{ engine: [elasticsearch] }") == {"shop"}
    assert covered('{ name: ["l*"] }') == {"logs"}
    assert covered("{ tags: { env: [prod] } }") == {"logs", "shop"}


@pytest.mark.parametrize(
    ("code", "problems", "pending"),
    [("ResourceNotFoundException", 0, 1), ("ThrottlingException", 1, 0)],
)
def test_unreadable_tags_leave_alarms_alone(search, run, store, aws, code, problems, pending):
    create(search)
    run()

    def refuse(**_):
        raise ClientError({"Error": {"Code": code, "Message": "no"}}, "ListTags")

    aws.events.register("before-call.opensearch.ListTags", refuse)
    report = run(problems=problems)
    assert (report.writes, len(report.not_ready)) == (0, pending)


def test_custom_alarms(search, run, store):
    create(search)
    run('custom_alarms: { x: { metric: M, statistic: Sum, comparison: ">", threshold: 1 } }')
    assert alarms(store)["logs", "x"].dimensions["DomainName"] == "logs"
