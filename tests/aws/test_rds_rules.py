"""Which alarms each kind of database gets, and that the documents agree."""

import json
import re
from pathlib import Path

import pytest

from autoalarms.providers.aws.services.rds_rules import DEFINITIONS, GIB, Facts

ROOT = Path(__file__).parents[2]

EVERY = {"cpu", "connections", "memory_free", "read_latency", "write_latency"}
DISK = {"ebs_byte_balance", "ebs_io_balance", "storage_free"}
VACUUM = {"transaction_ids", "replication_slot_lag"}
AURORA = {"buffer_cache_hit", "local_storage_free"}
AURORA_MYSQL = EVERY | AURORA | {"ebs_byte_balance", "undo_history_length", "blocked_transactions"}
CLUSTER = {"engine_uptime", "storage_network_throughput"}


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (Facts("instance", "postgres"), EVERY | DISK | VACUUM),
        (Facts("instance", "postgres", replica=True), EVERY | DISK | VACUUM | {"replica_lag"}),
        (Facts("instance", "postgres", insights=True), EVERY | DISK | VACUUM | {"db_load"}),
        (
            Facts("instance", "postgres", storage_can_grow=True),
            (EVERY | DISK | VACUUM) - {"storage_free"},
        ),
        (Facts("instance", "mysql"), EVERY | DISK | {"binlog_usage"}),
        (Facts("instance", "mariadb"), EVERY | DISK | {"binlog_usage"}),
        (Facts("instance", "sqlserver"), EVERY | DISK),
        (Facts("instance", "oracle"), EVERY | DISK),
        (Facts("instance", "db2"), EVERY | DISK),
        (Facts("instance", "aurora-mysql"), AURORA_MYSQL),
        (
            Facts("instance", "aurora-mysql", has_readers=True),
            AURORA_MYSQL | {"aurora_replica_lag"},
        ),
        (Facts("instance", "aurora-postgresql"), EVERY | AURORA | VACUUM),
        (
            Facts("instance", "aurora-postgresql", serverless=True, insights=True),
            (EVERY | AURORA | VACUUM) - {"local_storage_free"},
        ),
        (Facts("cluster", "aurora-postgresql"), CLUSTER),
        (
            Facts("cluster", "aurora-mysql"),
            CLUSTER | {"volume_free", "binlog_replication_error"},
        ),
        (Facts("cluster", "postgres"), set()),
    ],
    ids=lambda v: " ".join(str(x) for x in vars(v).values() if x) if isinstance(v, Facts) else "",
)
def test_alarms_per_engine_and_role(facts, expected):
    assert {d.id for d in DEFINITIONS if d.applies(facts)} == expected


def test_defaults_that_differ_by_engine():
    def default(alarm, engine):
        [definition] = [d for d in DEFINITIONS if d.id == alarm]
        return definition.default(Facts("instance", engine))[0]

    assert (default("memory_free", "mysql"), default("memory_free", "aurora-mysql")) == (10, 5)
    assert (default("replica_lag", "mysql"), default("replica_lag", "postgres")) == (60, 300)


def test_the_config_schema_lists_exactly_these_alarms_and_defaults():
    schema = json.loads((ROOT / "src/autoalarms/schemas/rds.schema.json").read_text())
    described = {
        name: float(re.search(r"Default (-?\d+)", rule["description"])[1])
        for name, rule in schema["$defs"]["rules"]["properties"].items()
    }
    assert described == {d.id: d.threshold for d in DEFINITIONS}


def test_the_user_documentation_lists_the_same_defaults():
    text = (ROOT / "docs/references/config.md").read_text()
    rows = re.findall(r"^\| `(\w+)` \| [^|]+ \| (-?[\d,]+)", text, re.M)
    documented = {name: float(value.replace(",", "")) for name, value in rows}
    assert documented == {d.id: d.threshold for d in DEFINITIONS}


def test_unknown_limits_are_reported_as_unknown():
    unknown = {d.id for d in DEFINITIONS if d.scale(Facts("instance", "postgres")) is None}
    assert {"connections", "memory_free", "storage_free", "db_load"} <= unknown


def test_conversions():
    facts = Facts("instance", "mysql", memory_bytes=8 * GIB, vcpus=4, storage_bytes=100 * GIB)
    scaled = {d.id: d.threshold * (d.scale(facts) or 0) for d in DEFINITIONS}
    assert scaled["read_latency"] == pytest.approx(0.02)  # seconds
    assert scaled["memory_free"] == pytest.approx(0.8 * GIB)
    assert scaled["storage_free"] == pytest.approx(10 * GIB)
    assert scaled["binlog_usage"] == pytest.approx(80 * GIB)
    assert scaled["db_load"] == 4
    assert scaled["replication_slot_lag"] == 10 * GIB
