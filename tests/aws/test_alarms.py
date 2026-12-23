from dataclasses import replace

import pytest
from botocore.exceptions import ClientError
from conftest import HOME

from autoalarms.core.models import AlarmSpec, ResourceKey, Severity, Target
from autoalarms.providers.aws.clients import Clients

SPEC = AlarmSpec(
    name="autoalarms/rds/instance/db1/read_latency/critical",
    resource=ResourceKey("instance", "db1"),
    metric="ReadLatency",
    namespace="AWS/RDS",
    dimensions={"DBInstanceIdentifier": "db1", "Role": "WRITER"},
    statistic="p90",
    comparison=">",
    threshold=0.02,
    period=60,
    evaluation_periods=5,
    datapoints_to_alarm=3,
    when_missing="missing",
    severity=Severity.CRITICAL,
    description="Reads are slow.",
)
PREFIX = "autoalarms/rds/"


def listed(store):
    return {a.spec.name: a for a in store.list_alarms(HOME, PREFIX)}


def many(count):
    return [replace(SPEC, name=f"{PREFIX}instance/db{i}/cpu/critical") for i in range(count)]


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"statistic": "Average"},
        {"statistic": "p99.9"},
        {"severity": Severity.WARNING},
        {"description": ""},
        {"dimensions": {}},
        {
            "statistic": "Average",
            "expression": "100 * a / b",
            "inputs": {"a": "ReadLatency", "b": "Other"},
        },
        *({"comparison": c} for c in (">", ">=", "<", "<=")),
        *({"when_missing": m} for m in ("ignore", "ok", "alarm", "missing")),
    ],
    ids=str,
)
def test_what_is_written_reads_back_the_same(store, changes):
    spec = replace(SPEC, **changes)
    store.put(HOME, spec)
    [alarm] = store.list_alarms(HOME, PREFIX)
    assert alarm.spec == spec
    assert alarm.owned
    assert alarm.tags == store.tags_for(HOME, spec)


def test_an_update_replaces_the_alarm(store):
    store.put(HOME, SPEC)
    store.put(HOME, replace(SPEC, threshold=0.5))
    assert [a.spec.threshold for a in store.list_alarms(HOME, PREFIX)] == [0.5]


@pytest.mark.parametrize(
    "edit",
    [
        {"Unit": "Milliseconds"},
        {"Threshold": 1.0},
        {"TreatMissingData": "breaching"},
        {"ComparisonOperator": "LessThanThreshold"},
    ],
    ids=str,
)
def test_hand_edits_are_noticed(store, cloudwatch, edit):
    store.put(HOME, SPEC)
    raw = cloudwatch.describe_alarms()["MetricAlarms"][0]
    keep = (
        *("AlarmName", "AlarmDescription", "Namespace", "MetricName", "Dimensions", "Period"),
        *("ExtendedStatistic", "ComparisonOperator", "Threshold", "EvaluationPeriods"),
        *("DatapointsToAlarm", "TreatMissingData"),
    )
    tags = [{"Key": k, "Value": v} for k, v in store.tags_for(HOME, SPEC).items()]
    cloudwatch.put_metric_alarm(**{k: raw[k] for k in keep}, Tags=tags)
    assert listed(store)[SPEC.name].spec == SPEC
    cloudwatch.put_metric_alarm(**{**{k: raw[k] for k in keep}, **edit}, Tags=tags)
    assert listed(store)[SPEC.name].spec != SPEC


def test_alarm_turned_into_metric_math_is_noticed(store, cloudwatch):
    store.put(HOME, SPEC)
    cloudwatch.put_metric_alarm(
        AlarmName=SPEC.name,
        ComparisonOperator="GreaterThanThreshold",
        EvaluationPeriods=1,
        Threshold=1,
        Metrics=[{"Id": "e1", "Expression": "TIME_SERIES(1)", "Period": 60}],
        Tags=[{"Key": k, "Value": v} for k, v in store.tags_for(HOME, SPEC).items()],
    )
    assert listed(store)[SPEC.name].spec != SPEC


def test_formula_with_mixed_inputs_is_noticed(store, cloudwatch):
    spec = replace(
        SPEC, statistic="Average", expression="a + b", inputs={"a": "ReadLatency", "b": "Other"}
    )
    store.put(HOME, spec)
    raw = cloudwatch.describe_alarms()["MetricAlarms"][0]
    raw["Metrics"][2]["MetricStat"]["Period"] = 300
    cloudwatch.put_metric_alarm(
        AlarmName=spec.name,
        ComparisonOperator=raw["ComparisonOperator"],
        EvaluationPeriods=raw["EvaluationPeriods"],
        Threshold=raw["Threshold"],
        Metrics=raw["Metrics"],
    )
    assert listed(store)[SPEC.name].spec != spec


def test_alarms_without_our_tag_are_not_ours(store, cloudwatch):
    cloudwatch.put_metric_alarm(
        AlarmName=SPEC.name,
        ComparisonOperator="GreaterThanThreshold",
        EvaluationPeriods=1,
        Threshold=1,
        MetricName="M",
        Namespace="N",
        Period=60,
        Statistic="Sum",
    )
    assert not listed(store)[SPEC.name].owned


def test_only_the_prefix_and_region_are_listed(store):
    store.put(HOME, SPEC)
    store.put(HOME, replace(SPEC, name="autoalarms/msk/x"))
    store.put(replace(HOME, region="us-east-1"), replace(SPEC, name=f"{PREFIX}elsewhere"))
    assert list(listed(store)) == [SPEC.name]


def test_many_alarms_are_read_with_a_search_and_deleted_in_batches(store, calls):
    specs = many(130)
    for spec in specs:
        store.put(HOME, spec)
    calls.clear()
    assert {n: a.spec for n, a in listed(store).items()} == {s.name: s for s in specs}
    assert "ListTagsForResource" not in calls
    calls.clear()
    store.delete(HOME, [s.name for s in specs])
    assert calls == ["DeleteAlarms", "DeleteAlarms"]
    assert listed(store) == {}


def test_alarms_the_search_has_not_seen_yet_are_still_ours(store, aws, monkeypatch):
    for spec in many(21):
        store.put(HOME, spec)
    search = store._clients.get("resourcegroupstaggingapi", HOME)

    class Late:
        def paginate(self, **_):
            return [{"ResourceTagMappingList": []}]

    monkeypatch.setattr(search, "get_paginator", lambda _: Late())
    assert all(a.owned for a in listed(store).values())


@pytest.mark.parametrize("operation", ["DescribeAlarms", "GetResources", "ListTagsForResource"])
def test_a_failed_read_raises_instead_of_returning_less(store, aws, monkeypatch, operation):
    for spec in many(1 if operation == "ListTagsForResource" else 21):
        store.put(HOME, spec)

    def refuse(self, name, params):
        if name == operation:
            raise ClientError({"Error": {"Code": "Throttling", "Message": "slow down"}}, name)
        return original(self, name, params)

    from botocore.client import BaseClient

    original = BaseClient._make_api_call
    monkeypatch.setattr(BaseClient, "_make_api_call", refuse)
    with pytest.raises(ClientError, match="slow down"):
        store.list_alarms(HOME, PREFIX)


def test_other_accounts_are_refused(aws):
    with pytest.raises(ValueError, match="999999999999"):
        Clients(HOME.account, aws).get("cloudwatch", Target("999999999999", "eu-west-1"))
