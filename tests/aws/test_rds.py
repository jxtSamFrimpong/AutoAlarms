import logging

import pytest
from botocore.exceptions import ClientError
from conftest import HOME

from autoalarms.core.config import parse
from autoalarms.core.models import ResourceKey
from autoalarms.core.ports import NotReady
from autoalarms.core.reconcile import reconcile
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.rds import Rds, default_connections
from autoalarms.providers.aws.services.rds_rules import GIB

LOGIN = {"MasterUsername": "admin1", "MasterUserPassword": "not-a-secret-1"}


@pytest.fixture
def rds(aws):
    return aws.client("rds", region_name=HOME.region)


@pytest.fixture
def service(aws, calls):
    return lambda: Rds(Clients(HOME.account, aws))


def create(rds, name, engine="postgres", size="db.m5.large", **extra):
    if not extra.get("DBClusterIdentifier"):
        extra = {"AllocatedStorage": 100, **LOGIN, **extra}
    rds.create_db_instance(DBInstanceIdentifier=name, Engine=engine, DBInstanceClass=size, **extra)


def create_cluster(rds, name="c", engine="aurora-mysql", size="db.r6g.large", members=2, **extra):
    rds.create_db_cluster(DBClusterIdentifier=name, Engine=engine, **LOGIN, **extra)
    for i in range(members):
        create(rds, f"{name}-{i}", engine, size, DBClusterIdentifier=name)


def configure(rds=""):
    return parse(
        {
            "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n"
            "reconcile: { obsolete_alarms: delete }\n",
            "rds.yaml": f"version: 1\nenabled: true\n{rds}",
        }
    )


def thresholds(service, store, cloud_config=None, only=None):
    """Reconcile, then read back CloudWatch thresholds as {(resource, alarm): threshold}."""
    report = reconcile(cloud_config or configure(), service(), store, HOME, only)
    assert report.problems == []
    alarms = store.list_alarms(HOME, "autoalarms/rds/")
    return {(a.spec.resource.name, a.spec.name.split("/")[4]): a.spec.threshold for a in alarms}


# Finding databases


def test_resources_are_described_for_matching(rds, service):
    create(
        rds,
        "shop",
        "sqlserver-se",
        LicenseModel="license-included",
        Tags=[{"Key": "env", "Value": "prod"}],
    )
    create_cluster(rds, engine="aurora-postgresql", members=1)
    found = {
        (r.kind, r.name): (r.attributes["engine"], dict(r.tags))
        for r in service().list_resources(HOME).resources
    }
    assert found == {
        ("instance", "shop"): ("sqlserver", {"env": "prod"}),
        ("instance", "c-0"): ("aurora-postgresql", {}),
        ("cluster", "c"): ("aurora-postgresql", {}),
    }


def test_one_lookup_gives_the_same_rules_as_the_full_list(rds, service):
    create(rds, "shop")
    create_cluster(rds)
    everything = service()
    for resource in everything.list_resources(HOME).resources:
        alone = service()
        same = alone.get_resource(HOME, resource.key)
        assert alone.rules(same) == everything.rules(resource)


def test_missing_database_is_none_but_an_error_is_an_error(rds, service, monkeypatch):
    assert service().get_resource(HOME, ResourceKey("instance", "gone")) is None
    assert service().get_resource(HOME, ResourceKey("cluster", "gone")) is None
    broken = service()
    client = broken._clients.get("rds", HOME)

    def refuse(**_):
        raise ClientError({"Error": {"Code": "Throttling", "Message": "slow"}}, "Describe")

    monkeypatch.setattr(client, "describe_db_instances", refuse)
    with pytest.raises(ClientError):
        broken.get_resource(HOME, ResourceKey("instance", "gone"))


@pytest.mark.parametrize("engine", ["docdb", "neptune"])
def test_other_services_in_the_same_api_are_ignored(rds, service, monkeypatch, engine):
    create(rds, "shop")
    one = service()
    client = one._clients.get("rds", HOME)
    raw = client.describe_db_instances()["DBInstances"][0]
    other = {**raw, "Engine": engine, "DBInstanceIdentifier": "other"}
    monkeypatch.setattr(client, "describe_db_instances", lambda **_: {"DBInstances": [other]})
    assert one.get_resource(HOME, ResourceKey("instance", "other")) is None


@pytest.mark.parametrize("status", ["creating", "deleting"])
def test_changing_database_is_not_ready(rds, service, monkeypatch, status):
    create(rds, "shop")
    one = service()
    client = one._clients.get("rds", HOME)
    raw = client.describe_db_instances()["DBInstances"][0]
    changed = {"DBInstances": [{**raw, "DBInstanceStatus": status}]}
    monkeypatch.setattr(client, "describe_db_instances", lambda **_: changed)
    with pytest.raises(NotReady):
        one.rules(one.get_resource(HOME, ResourceKey("instance", "shop")))


def test_instance_whose_cluster_just_vanished_is_not_ready(rds, service, monkeypatch):
    create_cluster(rds)
    one = service()
    describe = one._describe
    monkeypatch.setattr(
        one, "_describe", lambda t, kind, n: None if kind == "cluster" else describe(t, kind, n)
    )
    with pytest.raises(NotReady):
        one.rules(one.get_resource(HOME, ResourceKey("instance", "c-0")))


# Limits


@pytest.mark.parametrize(
    ("engine", "gib", "documented"),
    [
        ("mysql", 1, 60),
        ("mysql", 8, 630),
        ("aurora-mysql", 4, 90),
        ("aurora-mysql", 8, 135),
        ("aurora-mysql", 16, 1000),
        ("aurora-mysql", 64, 3000),
        ("postgres", 256, 5000),
        ("mysql", 768, 16000),
    ],
)
def test_default_connection_limits_match_aws(engine, gib, documented):
    # AWS calls its MySQL examples approximate.
    assert default_connections(engine, "", gib * GIB) == pytest.approx(documented, rel=0.05)


def test_mariadb_versions_and_engines_without_a_limit():
    old, new = (default_connections("mariadb", v, 8 * GIB) for v in ("10.4.3", "10.11.6"))
    assert old == pytest.approx(2 * new, rel=0.01)
    assert default_connections("sqlserver", "", 8 * GIB) is None
    assert default_connections("oracle", "", 8 * GIB) > 700


def test_connection_limit_set_by_the_user_is_used(rds, service, store):
    rds.create_db_parameter_group(
        DBParameterGroupName="mine", DBParameterGroupFamily="postgres16", Description="d"
    )
    rds.modify_db_parameter_group(
        DBParameterGroupName="mine",
        Parameters=[
            {
                "ParameterName": "max_connections",
                "ParameterValue": "200",
                "ApplyMethod": "pending-reboot",
            }
        ],
    )
    create(rds, "shop", DBParameterGroupName="mine")
    assert thresholds(service, store)["shop", "connections"] == 180


@pytest.mark.parametrize(("value", "expected"), [("0", None), ("500", 500), ("{x/2}", None)])
def test_sqlserver_needs_a_limit_set_by_the_user(
    rds, service, monkeypatch, caplog, value, expected
):
    create(rds, "shop", "sqlserver-se", LicenseModel="license-included")
    one = service()
    monkeypatch.setattr(one, "_chosen_parameters", lambda *_: {"user connections": value})
    shop = one.get_resource(HOME, ResourceKey("instance", "shop"))
    with caplog.at_level(logging.WARNING):
        has_alarm = "connections" in {r.id for r in one.rules(shop)}
    assert has_alarm is (expected is not None)
    assert ("no limit known, so no connections alarm" in caplog.text) is (expected is None)


def test_hardware_unknown_to_ec2_skips_alarms_but_an_error_does_not(rds, service, monkeypatch):
    create(rds, "odd", size="db.zz9.large")
    one = service()
    odd = one.get_resource(HOME, ResourceKey("instance", "odd"))
    ids = {r.id for r in one.rules(odd)}
    assert "cpu" in ids
    assert not ids & {"memory_free", "connections"}

    two = service()

    def refuse(**_):
        raise ClientError({"Error": {"Code": "Throttling", "Message": "slow"}}, "Describe")

    monkeypatch.setattr(two._clients.get("ec2", HOME), "describe_instance_types", refuse)
    with pytest.raises(ClientError):
        two.rules(odd)


def test_oracle_class_with_extra_memory(service):
    one = service()
    plain = one._hardware.capacity(HOME, "db.r5.4xlarge")
    double = one._hardware.capacity(HOME, "db.r5.4xlarge.tpc2.mem2x")
    assert double.memory_bytes == 2 * plain.memory_bytes


def test_serverless_uses_its_largest_size(rds, service, store):
    create_cluster(
        rds,
        engine="aurora-postgresql",
        size="db.serverless",
        members=1,
        ServerlessV2ScalingConfiguration={"MinCapacity": 0.5, "MaxCapacity": 64},
    )
    found = thresholds(service, store)
    assert found["c-0", "memory_free"] == pytest.approx(0.05 * 128 * GIB)
    assert found["c-0", "connections"] == 1800  # AWS caps it at 2000 for such a low minimum
    assert ("c", "engine_uptime") in found
    assert ("c", "storage_network_throughput") not in found


# With the engine and CloudWatch


def test_thresholds_reach_cloudwatch_in_its_own_units(rds, service, store):
    create(rds, "shop")
    found = thresholds(service, store)
    assert found["shop", "read_latency"] == pytest.approx(0.02)
    assert found["shop", "memory_free"] == pytest.approx(0.8 * GIB)
    assert found["shop", "storage_free"] == pytest.approx(10 * GIB)


def test_cluster_alarms_watch_the_writer(rds, service, store):
    create_cluster(rds)
    thresholds(service, store)
    alarms = {a.spec.name: a.spec for a in store.list_alarms(HOME, "autoalarms/rds/")}
    uptime = alarms["autoalarms/rds/cluster/c/engine_uptime/critical"]
    assert uptime.dimensions == {"DBClusterIdentifier": "c", "Role": "WRITER"}
    network = alarms["autoalarms/rds/cluster/c/storage_network_throughput/critical"]
    assert network.threshold == pytest.approx(0.8 * 0.75e9 / 8)  # 0.75 Gbps baseline
    blocked = alarms["autoalarms/rds/instance/c-0/blocked_transactions/critical"]
    assert blocked.inputs == {"a": "BlockedTransactions", "b": "ActiveTransactions"}


def test_the_whole_life_of_a_database(rds, service, store, calls):
    create(rds, "shop")
    create_cluster(rds)
    thresholds(service, store)
    calls.clear()
    before = thresholds(service, store)
    assert calls.writes == []

    rds.modify_db_instance(
        DBInstanceIdentifier="shop",
        DBInstanceClass="db.m5.xlarge",
        AllocatedStorage=200,
        ApplyImmediately=True,
    )
    calls.clear()
    after = thresholds(service, store, only=ResourceKey("instance", "shop"))
    changed = {key for key in after if before[key] != after[key]}
    assert changed == {("shop", a) for a in ("memory_free", "connections", "storage_free")}
    assert calls.writes == ["PutMetricAlarm"] * 3
    assert after.keys() == before.keys()

    rds.delete_db_instance(DBInstanceIdentifier="shop", SkipFinalSnapshot=True)
    left = thresholds(service, store, only=ResourceKey("instance", "shop"))
    assert {name for name, _ in left} == {"c", "c-0", "c-1"}


def test_descriptions_say_where_the_threshold_comes_from(rds, service, store):
    create(rds, "shop")
    text = """
alarms: { cpu: { threshold: 70 } }
custom_alarms:
  deadlocks: { metric: Deadlocks, statistic: Average, comparison: ">", threshold: 1 }
"""
    thresholds(service, store, configure(text))
    said = {a.spec.name.split("/")[4]: a.spec for a in store.list_alarms(HOME, "autoalarms/")}
    assert said["cpu"].description.endswith("Threshold: from your configuration.")
    assert said["read_latency"].description.endswith("Threshold: AWS guidance.")
    assert said["memory_free"].description.endswith("Threshold: AutoAlarms default.")
    assert said["deadlocks"].dimensions == {"DBInstanceIdentifier": "shop"}
