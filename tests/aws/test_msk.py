from pathlib import Path

import pytest
from conftest import HOME
from kafka_fake import Kafka

from autoalarms.core.config import parse
from autoalarms.core.models import ResourceKey
from autoalarms.core.reconcile import reconcile
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.msk import Msk
from autoalarms.providers.aws.services.msk_rules import DEFINITIONS, Facts, recommended_partitions

ALWAYS = {"cpu", "partitions"}
STANDARD = ALWAYS | {"under_min_isr", "disk_used", "heap_memory"}
DETAILED = {
    *("request_handler_idle", "network_processor_idle"),
    *("file_descriptors", "memory_mapped_files"),
}


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (Facts("cluster", "standard"), {"offline_partitions"}),
        (Facts("cluster", "express"), set()),
        (Facts("cluster", "serverless"), set()),
        (Facts("broker", "standard", "kafka.m7g.large"), STANDARD),
        (Facts("broker", "standard", "kafka.t3.small"), STANDARD | {"cpu_credits"}),
        (Facts("broker", "standard", "kafka.m7g.large", detailed=True), STANDARD | DETAILED),
        (Facts("broker", "standard", "kafka.m7g.large", iam=True), STANDARD | {"iam_connections"}),
        (Facts("broker", "express", "express.m7g.large"), ALWAYS),
        (
            Facts("broker", "express", "express.m7g.large", detailed=True, iam=True),
            ALWAYS | {"iam_connections", "iam_connection_rate"},
        ),
    ],
    ids=lambda v: " ".join(str(x) for x in vars(v).values() if x) if isinstance(v, Facts) else "",
)
def test_alarms_per_cluster_type(facts, expected):
    assert {d.id for d in DEFINITIONS if d.applies(facts)} == expected


@pytest.mark.parametrize(
    ("size", "partitions"),
    [
        ("kafka.t3.small", 300),
        ("kafka.m5.xlarge", 1000),
        ("kafka.m7g.2xlarge", 2000),
        ("kafka.m8g.24xlarge", 4000),
        ("express.m7g.4xlarge", 6000),
        ("express.m7g.16xlarge", 20000),
        ("express.m9g.48xlarge", None),
        ("kafka.m9g.nano", None),
    ],
)
def test_recommended_partitions(size, partitions):
    kind = "express" if size.startswith("express") else "standard"
    assert recommended_partitions(Facts("broker", kind, size)) == partitions


@pytest.fixture
def kafka(aws):
    return Kafka(aws)


@pytest.fixture
def run(aws, store):
    def go(text="", only=None, problems=0):
        config = parse(
            {
                "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n"
                "reconcile: { obsolete_alarms: delete }\n",
                "msk.yaml": f"version: 1\nenabled: true\n{text}",
            }
        )
        report = reconcile(config, Msk(Clients(HOME.account, aws)), store, HOME, only)
        assert len(report.problems) == problems, report.problems
        return report

    return go


def broker(number):
    return ResourceKey("broker", f"orders/{number}")


def alarms(store):
    """{(resource, alarm): spec}"""
    found = {}
    for a in store.list_alarms(HOME, "autoalarms/msk/"):
        found[a.spec.resource.name, a.spec.name.split("/")[-2]] = a.spec
    return found


def test_a_cluster_and_each_broker_get_alarms(kafka, run, store, calls):
    kafka.create()
    run()
    found = alarms(store)
    assert {name for name, _ in found} == {"orders", "orders/1", "orders/2", "orders/3"}
    cpu = found["orders/2", "cpu"]
    assert cpu.dimensions == {"Cluster Name": "orders", "Broker ID": "2"}
    assert (cpu.expression, cpu.inputs) == ("a + b", {"a": "CpuUser", "b": "CpuSystem"})
    assert (cpu.period, cpu.datapoints_to_alarm) == (300, 3)
    assert found["orders/1", "partitions"].threshold == 1000
    assert found["orders", "offline_partitions"].dimensions == {"Cluster Name": "orders"}
    calls.clear()
    run()
    assert calls.writes == []


def test_brokers_that_come_and_go(kafka, run, store):
    kafka.create()
    run()
    kafka.brokers["orders"] = [1, 3, 5]  # AWS does not reuse numbers in order
    report = run()
    assert {n.split("/")[4] for n in report.created} == {"5"}
    assert {n.split("/")[4] for n in report.deleted} == {"2"}


def test_a_cluster_from_creation_to_deletion(kafka, run, store):
    kafka.create()
    kafka.states["orders"] = "CREATING"
    assert run().not_ready == [ResourceKey("cluster", "orders")]
    assert alarms(store) == {}
    kafka.states["orders"] = "ACTIVE"
    assert run().created
    for state in ("HEALING", "MAINTENANCE", "REBOOTING_BROKER"):
        kafka.states["orders"] = state
        report = run()
        assert (report.writes, report.not_ready) == (0, []), state
    kafka.states["orders"] = "UPDATING"  # brokers are being added, but are not listed yet
    report = run()
    assert report.not_ready == [ResourceKey("cluster", "orders"), *map(broker, (1, 2, 3))]
    assert (report.writes, len(report.unchanged)) == (0, 16)
    kafka.states["orders"] = "DELETING"
    assert run().not_ready
    kafka.delete("orders")
    run()
    assert alarms(store) == {}


def test_a_failed_cluster_is_left_out(kafka, run, store):
    kafka.create()
    kafka.states["orders"] = "FAILED"
    report = run()
    assert (report.created, report.not_ready) == ([], [])


def test_serverless_clusters_get_only_the_alarms_users_define(kafka, run, store):
    kafka.serverless("light")
    run()
    assert alarms(store) == {}
    run("""
custom_alarms:
  lag:
    { metric: SumOffsetLag, level: cluster, statistic: Average, comparison: ">=", threshold: 100,
      dimensions: { "Consumer Group": checkout, Topic: orders } }
""")
    assert alarms(store)["light", "lag"].dimensions == {
        "Cluster Name": "light",
        "Consumer Group": "checkout",
        "Topic": "orders",
    }


LAG = 'custom_alarms: { lag: { metric: M, statistic: Sum, comparison: ">", threshold: 1 } }\n'


def test_a_custom_alarm_that_cannot_reach_a_serverless_cluster_is_reported(kafka, run, store):
    kafka.create(brokers=[1])
    kafka.serverless("light")
    [problem] = run(LAG, problems=1).problems
    assert problem.startswith("light: custom alarm lag does not reach it")
    assert "level: cluster" in problem
    off = "{ match: { broker_type: [serverless] }, custom_alarms: { lag: { enabled: false } } }"
    run(LAG + f"overrides: [{off}]\n")
    run(LAG + "select: { exclude: [{ name: [light] }] }\n")
    assert ("orders/1", "lag") in alarms(store)


def test_an_express_cluster(kafka, run, store):
    kafka.create(
        "fast",
        [1, 2],
        "express.m7g.4xlarge",
        EnhancedMonitoring="PER_BROKER",
        ClientAuthentication={"Sasl": {"Iam": {"Enabled": True}}},
    )
    kafka.create("newer", [1], "express.m9g.48xlarge")
    run()
    found = {key: spec.threshold for key, spec in alarms(store).items()}
    broker = {"cpu": 60, "partitions": 6000, "iam_connections": 2400, "iam_connection_rate": 80}
    assert found == {
        **{(f"fast/{b}", alarm): t for b in (1, 2) for alarm, t in broker.items()},
        ("newer/1", "cpu"): 60,  # a size we do not know yet, so no partition limit
    }


def test_monitoring_level_and_iam_are_read_from_the_cluster(kafka, run, store):
    kafka.create(
        brokers=[1],
        EnhancedMonitoring="PER_BROKER",
        ClientAuthentication={"Sasl": {"Iam": {"Enabled": True}}},
    )
    run()
    found = alarms(store)
    assert found["orders/1", "request_handler_idle"].threshold == pytest.approx(0.3)
    iam = found["orders/1", "iam_connections"]
    assert (iam.threshold, iam.statistic) == (2400, "Sum")
    assert iam.dimensions["Client Authentication"] == "IAM"
    assert found["orders/1", "iam_connection_rate"].threshold == 80


def test_names_and_tags_cover_a_whole_cluster_or_one_broker(kafka, run, store):
    kafka.create("orders", [1, 2])
    kafka.create("events", [1])

    def covered(text):
        run(text)
        return {name for name, _ in alarms(store)}

    whole = {"orders", "orders/1", "orders/2"}
    assert covered('select: { include: [{ name: ["orders"] }] }') == whole
    assert covered('select: { include: [{ name: ["orders/2"] }] }') == {"orders/2"}
    assert covered('select: { exclude: [{ name: ["orders"] }] }') == {"events", "events/1"}
    assert covered("select: { exclude: [{ tags: { env: [prod] } }] }") == set()
    assert covered("select: { include: [{ broker_type: [express] }] }") == set()


def test_one_broker_can_differ(kafka, run, store):
    kafka.create()
    run('overrides: [{ match: { name: ["orders/2"] }, alarms: { cpu: { threshold: 75 } } }]')
    found = alarms(store)
    assert [found[f"orders/{b}", "cpu"].threshold for b in (1, 2, 3)] == [60, 75, 60]


def test_custom_alarms_default_to_brokers(kafka, run, store):
    kafka.create(brokers=[1])
    run('custom_alarms: { net: { metric: M, statistic: Sum, comparison: ">", threshold: 1 } }')
    assert ("orders/1", "net") in alarms(store)
    assert ("orders", "net") not in alarms(store)


def test_one_resource_can_be_reconciled_alone(kafka, run, store):
    kafka.create()
    run(only=ResourceKey("broker", "orders/2"))
    assert {name for name, _ in alarms(store)} == {"orders/2"}
    assert Msk(None).related(HOME, ResourceKey("broker", "orders/2")) == ()


def test_the_example_config_works(kafka, run, store):
    text = (Path(__file__).parents[2] / "config/examples/msk.yaml").read_text()
    kafka.create()
    run(text.replace("version: 1\nenabled: true\n", ""))
    found = alarms(store)
    assert found["orders", "checkout_lag"].threshold == 10000
    assert found["orders/1", "cpu"].threshold == 70
