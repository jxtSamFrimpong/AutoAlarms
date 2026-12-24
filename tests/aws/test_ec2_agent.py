from datetime import UTC, datetime, timedelta

import pytest
from conftest import HOME
from test_ec2 import alarms, ec2, group, launch, names, run, scaling  # noqa: F401

from autoalarms.core.models import ResourceKey
from autoalarms.providers.aws.messages import about_alarm

LINUX = {"device": "nvme0n1p1", "fstype": "xfs", "path": "/"}
DATA = {"device": "nvme1n1", "fstype": "ext4", "path": "/data"}


@pytest.fixture
def send(aws):
    api = aws.client("cloudwatch", region_name=HOME.region)

    def go(sender, metric, /, namespace="CWAgent", **dimensions):
        pairs = {"InstanceId": sender, **dimensions}
        named = [{"Name": k, "Value": v} for k, v in pairs.items()]
        data = [{"MetricName": metric, "Value": 1, "Dimensions": named}]
        api.put_metric_data(Namespace=namespace, MetricData=data)

    return go


def inside(store):
    """{(resource, disk or "", alarm): spec} of the alarms on the agent's metrics"""
    found = {}
    for a in store.list_alarms(HOME, "autoalarms/ec2/"):
        if a.spec.namespace == "CWAgent":
            path, rule, _ = a.spec.name.rsplit("/", 2)
            name = a.spec.resource.name
            found[name, path.split(name)[1].removeprefix("/"), rule] = a.spec
    return found


def test_linux(ec2, run, store, send, calls):  # noqa: F811
    one = launch(ec2)
    send(one, "mem_used_percent", InstanceType="m5.large")
    send(one, "swap_used_percent")
    for disk in (LINUX, DATA):
        send(one, "disk_used_percent", **disk)
        send(one, "disk_inodes_free", **disk)
    send(one, "disk_inodes_total", **DATA)
    run()
    found = inside(store)
    assert set(found) == {
        (one, "", "memory"),
        (one, "", "swap"),
        (one, "disk:/", "disk_used"),
        (one, "disk:/data", "disk_used"),
        (one, "disk:/data", "disk_inodes"),  # the total is needed for a percentage
    }
    assert found[one, "", "memory"].dimensions == {"InstanceId": one, "InstanceType": "m5.large"}
    disk = found[one, "disk:/data", "disk_used"]
    assert disk.dimensions == {"InstanceId": one, **DATA}
    assert disk.description.startswith(f"web ({one}): /data: The disk")
    assert found[one, "disk:/data", "disk_inodes"].expression == "100 * a / b"
    calls.clear()
    assert run().writes == 0
    assert run(only=ResourceKey("instance", one)).writes == 0
    assert calls.writes == []


@pytest.mark.parametrize("prefix", [("Memory ", "LogicalDisk ", "Paging File "), ("", "", "")])
def test_windows(ec2, run, store, send, prefix):  # noqa: F811
    one = launch(ec2)
    memory, disk, paging = prefix
    send(one, f"{memory}% Committed Bytes In Use", objectname="Memory")
    send(one, f"{paging}% Usage", objectname="Paging File", instance="\\??\\C:\\pagefile.sys")
    for drive in ("C:", "D:", "_Total", "HarddiskVolume1"):
        send(one, f"{disk}% Free Space", objectname="LogicalDisk", instance=drive)
    run()
    found = inside(store)
    assert set(found) == {
        (one, "", "memory"),
        (one, "", "swap"),
        (one, "disk:C:", "disk_used"),
        (one, "disk:D:", "disk_used"),
    }
    drive = found[one, "disk:C:", "disk_used"]
    assert (drive.expression, drive.threshold, drive.comparison) == ("100 - a", 80, ">")


def test_what_is_not_a_real_disk(ec2, run, store, send):  # noqa: F811
    one = launch(ec2)
    send(one, "disk_used_percent", path="/run", fstype="tmpfs")
    send(one, "disk_used_percent", path="/snap/core/1", fstype="ext4")
    send(one, "disk_used_percent")  # added up over all disks
    run()
    assert inside(store) == {}


def test_a_disk_with_a_new_device_name(ec2, aws, run, store, send):  # noqa: F811
    one = launch(ec2)
    send(one, "disk_used_percent", **DATA)
    send(one, "disk_used_percent", **{**DATA, "device": "xnew"})

    def only_new(parsed, **_):
        parsed["Metrics"] = [
            m for m in parsed["Metrics"] if {"Name": "device", "Value": "xnew"} in m["Dimensions"]
        ]

    def watch(params, context, **_):
        context["recent"] = "PT3H" in str(params["body"])

    def filtered(parsed, context, **_):
        if context.get("recent"):
            only_new(parsed)

    aws.events.register("before-call.cloudwatch.ListMetrics", watch)
    aws.events.register("after-call.cloudwatch.ListMetrics", filtered)
    run()
    assert inside(store)[one, "disk:/data", "disk_used"].dimensions["device"] == "xnew"


def test_new_instances_are_checked_until_metrics_arrive(ec2, aws, run, store, send):  # noqa: F811
    one = launch(ec2)
    key = ResourceKey("instance", one)
    assert run(only=key).not_ready == [key]
    send(one, "mem_used_percent")
    report = run(only=key)
    assert (report.not_ready, len(report.created)) == ([], 1)


def test_old_or_unwanted_instances_are_not_checked_again(
    ec2,  # noqa: F811
    scaling,  # noqa: F811
    aws,
    run,  # noqa: F811
):

    group(ec2, scaling)
    assert run().not_ready == []  # members, which get no alarms here
    launch(ec2)

    def age(parsed, **_):
        for reservation in parsed["Reservations"]:
            for instance in reservation["Instances"]:
                instance["LaunchTime"] = datetime.now(UTC) - timedelta(hours=2)

    aws.events.register("after-call.ec2.DescribeInstances", age)
    assert run().not_ready == []


def test_a_removed_disk_and_a_terminated_instance(ec2, aws, run, store, send):  # noqa: F811
    one = launch(ec2)
    send(one, "disk_used_percent", **DATA)
    run()
    ec2.terminate_instances(InstanceIds=[one])
    report = run(only=ResourceKey("instance", one))
    assert any("disk:/data" in name for name in report.deleted)
    assert names(store) == set()


def test_settings_apply_to_every_disk(ec2, run, store, send):  # noqa: F811
    one = launch(ec2)
    for disk in (LINUX, DATA):
        send(one, "disk_used_percent", **disk)
    run("alarms: { disk_used: { threshold: 90, warning: { enabled: true } } }")
    listed = [a.spec for a in store.list_alarms(HOME, "autoalarms/") if "disk:" in a.spec.name]
    assert sorted(a.threshold for a in listed) == [70, 70, 90, 90]


@pytest.mark.parametrize("alone", [True, False])
def test_custom_alarms_on_agent_metrics(ec2, run, store, send, alone):  # noqa: F811
    one = launch(ec2)
    send(one, "procstat_lookup_pid_count", exe="nginx", pid_finder="native")
    send(one, "procstat_lookup_pid_count", exe="cron", pid_finder="native")
    alarm = 'namespace: CWAgent, statistic: Minimum, comparison: "<", threshold: 1'
    text = (
        f"custom_alarms: {{ web: {{ metric: procstat_lookup_pid_count, {alarm}, "
        f"dimensions: {{ exe: nginx }} }}, none: {{ metric: x, {alarm} }} }}"
    )
    run(text, ResourceKey("instance", one) if alone else None)
    found = alarms(store)
    assert found[one, "web"].dimensions == {
        "InstanceId": one,
        "exe": "nginx",
        "pid_finder": "native",
    }
    assert found[one, "none"].dimensions == {"InstanceId": one}


def test_a_refused_listing_changes_nothing(ec2, aws, store, run, send):  # noqa: F811
    one = launch(ec2)
    send(one, "mem_used_percent")
    run()

    def refuse(**_):
        raise RuntimeError("no")

    aws.events.register("before-call.cloudwatch.ListMetrics", refuse)
    with pytest.raises(AssertionError, match="could not list resources"):
        run()
    assert (one, "", "memory") in inside(store)


@pytest.mark.parametrize(
    ("name", "description", "title"),
    [
        ("i-1", "web (i-1): The CPU is busy.", "web (i-1)"),
        ("i-1/disk:/data", "web (i-1): /data: The disk", "web (i-1)/disk:/data"),
        ("i-1", "Changed by hand", "i-1"),
        ("orders", "orders: Memory (RAM) is low: x", "orders"),
        ("i-12", "web (i-1): The CPU is busy.", "i-12"),
    ],
)
@pytest.mark.parametrize(("state", "before"), [("ALARM", "OK"), ("OK", "ALARM")])
def test_messages_show_the_name(name, description, title, state, before):
    event = {
        "detail-type": "CloudWatch Alarm State Change",
        "region": "eu-west-1",
        "resources": [f"arn:aws:cloudwatch:eu-west-1:{HOME.account}:alarm:x"],
        "detail": {
            "alarmName": f"autoalarms/ec2/instance/{name}/cpu/critical",
            "state": {"value": state},
            "previousState": {"value": before},
            "configuration": {"description": description},
        },
    }
    [_, _, message] = about_alarm(event, "autoalarms")
    assert message.title.startswith(f"{title}: cpu ")
