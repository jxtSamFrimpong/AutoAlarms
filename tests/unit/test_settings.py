import logging

import pytest

from autoalarms.core.config import ConfigError, parse
from autoalarms.core.models import Resource, Rule, Severity, Target
from autoalarms.core.settings import alarms_for

CPU = Rule("cpu", 90, fires_when_low=False, suggested_warning=80)
MEMORY = Rule("memory_free", 10, fires_when_low=True, evaluation_periods=15, datapoints_to_alarm=15)


def db(name="orders-db", kind="instance", region="eu-west-1", **tags):
    return Resource(Target("1", region), "rds", kind, name, tags, {"engine": "postgres"})


def resolve(text, resource=None, rules=(CPU, MEMORY)):
    config = parse(
        {
            "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n",
            "rds.yaml": "version: 1\nenabled: true\n" + text,
        }
    )
    found = alarms_for(config.services["rds"], resource or db(), rules)
    return {(a.rule_id, a.severity.value): a for a in found}


def thresholds(*args, **kwargs):
    return {key: a.threshold for key, a in resolve(*args, **kwargs).items()}


def test_defaults_have_no_warnings():
    assert thresholds("") == {("cpu", "critical"): 90, ("memory_free", "critical"): 10}


ONE_DATABASE = """
alarms:
  cpu: { threshold: 85 }
custom_alarms:
  deadlocks: { metric: Deadlocks, statistic: Average, comparison: ">", threshold: 1 }
overrides:
  - match: { name: ["orders-db"] }
    alarms:
      cpu: { threshold: 95 }
      memory_free: { enabled: false }
    custom_alarms:
      deadlocks: { threshold: 5 }
"""


def test_one_database_can_differ_from_all_the_others():
    assert thresholds(ONE_DATABASE, db("orders-db")) == {
        ("cpu", "critical"): 95,
        ("deadlocks", "critical"): 5,
    }
    assert thresholds(ONE_DATABASE, db("orders-db-2")) == {
        ("cpu", "critical"): 85,
        ("memory_free", "critical"): 10,
        ("deadlocks", "critical"): 1,
    }


def test_later_overrides_win_field_by_field():
    text = """
overrides:
  - match: { tags: { env: [prod] } }
    alarms: { cpu: { threshold: 70, period: 300 } }
  - match: { name: ["orders-*"] }
    alarms: { cpu: { threshold: 95 } }
"""
    cpu = resolve(text, db(env="prod"))["cpu", "critical"]
    assert (cpu.threshold, cpu.period) == (95, 300)


def test_an_override_cannot_bring_back_an_excluded_resource():
    text = """
select: { exclude: [{ name: ["orders-db"] }] }
overrides: [{ match: { name: ["orders-db"] }, alarms: { cpu: { threshold: 95 } } }]
"""
    assert resolve(text) == {}


def test_disabled_service_has_no_alarms():
    config = parse(
        {
            "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n",
            "rds.yaml": "version: 1\nenabled: false\n",
        }
    )
    assert alarms_for(config.services["rds"], db(), [CPU]) == []


def test_warning_uses_the_suggestion_or_the_users_number():
    on = "alarms: { cpu: { warning: { enabled: true } } }"
    assert thresholds(on)["cpu", "warning"] == 80
    override = """
overrides: [{ match: { name: ["orders-db"] }, alarms: { cpu: { warning: { threshold: 70 } } } }]
"""
    assert thresholds(on + override)["cpu", "warning"] == 70


@pytest.mark.parametrize(
    ("alarm", "message"),
    [
        ("memory_free: { warning: { enabled: true } }", "the warning needs a threshold"),
        ("memory_free: { warning: { enabled: true, threshold: 5 } }", "must be above"),
        ("cpu: { warning: { enabled: true, threshold: 95 } }", "must be below"),
        ("cpu: { threshold: 80, warning: { enabled: true } }", "must be below"),
        ("cpu: { datapoints_to_alarm: 6 }", "must not exceed evaluation_periods"),
    ],
)
def test_contradictory_settings_are_refused(alarm, message):
    with pytest.raises(ConfigError, match=f"^orders-db: .*{message}"):
        resolve(f"alarms: {{ {alarm} }}")


def test_changing_only_the_window_requires_every_datapoint_in_it():
    cpu = resolve("alarms: { cpu: { evaluation_periods: 3 } }")["cpu", "critical"]
    assert (cpu.datapoints_to_alarm, cpu.evaluation_periods) == (3, 3)
    cpu = resolve("alarms: { cpu: { evaluation_periods: 10, datapoints_to_alarm: 4 } }")[
        "cpu", "critical"
    ]
    assert (cpu.datapoints_to_alarm, cpu.evaluation_periods) == (4, 10)


def test_custom_alarms_only_apply_at_their_level():
    text = """
custom_alarms:
  volume:
    { metric: VolumeBytesUsed, level: cluster, statistic: Average, comparison: ">", threshold: 1,
      severity: warning, dimensions: { Role: WRITER } }
"""
    assert ("volume", "warning") not in resolve(text)
    volume = resolve(text, db(kind="cluster"), rules=())["volume", "warning"]
    assert volume.severity is Severity.WARNING
    assert volume.custom.dimensions == {"Role": "WRITER"}
    assert (volume.period, volume.datapoints_to_alarm) == (60, 5)


def test_alarm_that_does_not_apply_is_logged(caplog):
    with caplog.at_level(logging.INFO):
        found = resolve("alarms: { binlog_usage: { threshold: 5 } }")
    assert ("binlog_usage", "critical") not in found
    assert "binlog_usage does not apply to orders-db" in caplog.text
