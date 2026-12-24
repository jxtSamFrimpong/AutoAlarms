import pytest
from botocore.exceptions import ClientError
from conftest import HOME

from autoalarms.core.config import parse
from autoalarms.core.models import ResourceKey
from autoalarms.core.reconcile import reconcile
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.ec2 import Ec2
from autoalarms.providers.aws.services.ec2_rules import DEFINITIONS, Facts

BASIC = {"cpu", "status_system", "status_instance"}


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (Facts("instance"), BASIC),
        (Facts("instance", nitro=True), BASIC | {"status_disks"}),
        (Facts("instance", gpu_checks=True), BASIC | {"status_performance"}),
        (Facts("instance", 2, limited_credits=True), BASIC | {"cpu_credits"}),
        (Facts("group"), {"cpu"}),
        (Facts("group", counts_instances=True), {"cpu", "group_capacity"}),
    ],
)
def test_alarms_per_kind(facts, expected):
    assert {d.id for d in DEFINITIONS if d.applies(facts)} == expected


@pytest.fixture
def ec2(aws):
    return aws.client("ec2", region_name=HOME.region)


@pytest.fixture
def scaling(aws):
    return aws.client("autoscaling", region_name=HOME.region)


@pytest.fixture
def run(aws, store):
    def go(text="", only=None, obsolete="delete"):
        config = parse(
            {
                "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n"
                f"reconcile: {{ obsolete_alarms: {obsolete} }}\n",
                "ec2.yaml": f"version: 1\nenabled: true\n{text}",
            }
        )
        report = reconcile(config, Ec2(Clients(HOME.account, aws)), store, HOME, only)
        assert report.problems == []
        return report

    return go


def image(ec2):
    return ec2.describe_images()["Images"][0]["ImageId"]


def launch(ec2, name="web", size="m5.large", **extra):
    tags = [{"Key": "Name", "Value": name}, {"Key": "env", "Value": "prod"}]
    [made] = ec2.run_instances(
        ImageId=image(ec2),
        MinCount=1,
        MaxCount=1,
        InstanceType=size,
        TagSpecifications=[{"ResourceType": "instance", "Tags": tags}],
        **extra,
    )["Instances"]
    return made["InstanceId"]


def group(ec2, scaling, name="shop", size=2):
    scaling.create_launch_configuration(
        LaunchConfigurationName=name, ImageId=image(ec2), InstanceType="m5.large"
    )
    scaling.create_auto_scaling_group(
        AutoScalingGroupName=name,
        LaunchConfigurationName=name,
        MinSize=size,
        MaxSize=5,
        VPCZoneIdentifier=ec2.describe_subnets()["Subnets"][0]["SubnetId"],
        Tags=[{"Key": "env", "Value": "prod", "PropagateAtLaunch": True}],
    )


def alarms(store):
    """{(resource, alarm): spec}"""
    found = {}
    for a in store.list_alarms(HOME, "autoalarms/ec2/"):
        found[a.spec.resource.name, a.spec.name.split("/")[-2]] = a.spec
    return found


def names(store):
    return {name for name, _ in alarms(store)}


def test_two_instances_with_one_name_stay_apart(ec2, run, store, calls):
    first, second = launch(ec2), launch(ec2)
    run()
    found = alarms(store)
    assert names(store) == {first, second}
    assert found[first, "cpu"].dimensions == {"InstanceId": first}
    assert found[first, "cpu"].description.startswith(f"web ({first}): ")
    assert (first, "status_disks") in found
    calls.clear()
    assert run().writes == 0
    assert calls.writes == []


def test_renaming_keeps_the_alarms(ec2, run, store):
    one = launch(ec2)
    before = {a.spec.name for a in (run(), store.list_alarms(HOME, "autoalarms/"))[1]}
    ec2.create_tags(Resources=[one], Tags=[{"Key": "Name", "Value": "api"}])
    report = run()
    assert (report.created, report.deleted) == ([], [])
    assert {a.spec.name for a in store.list_alarms(HOME, "autoalarms/")} == before
    assert alarms(store)[one, "cpu"].description.startswith("api (")


@pytest.mark.parametrize(
    ("size", "credits", "threshold"),
    [("t2.micro", "standard", 10), ("t3.micro", "standard", 20), ("t3.micro", "unlimited", None)],
)
def test_credits_matter_only_when_they_are_limited(ec2, aws, run, store, size, credits, threshold):
    one = launch(ec2, size=size)

    def say(parsed, **_):  # moto always answers "standard"
        for spec in parsed["InstanceCreditSpecifications"]:
            spec["CpuCredits"] = credits

    aws.events.register("after-call.ec2.DescribeInstanceCreditSpecifications", say)
    run()
    found = alarms(store).get((one, "cpu_credits"))
    assert (found and found.threshold) == threshold


def test_unknown_hardware_still_gets_the_basics(ec2, run, store, monkeypatch):
    one = launch(ec2)
    monkeypatch.setattr(
        "autoalarms.providers.aws.services.hardware.Hardware.capacity", lambda *_: None
    )
    run()
    assert {alarm for _, alarm in alarms(store)} == BASIC
    assert names(store) == {one}


def test_groups_are_watched_instead_of_their_members(ec2, scaling, run, store):
    group(ec2, scaling)
    alone = launch(ec2)
    run()
    assert names(store) == {"shop", alone}
    assert alarms(store)["shop", "cpu"].dimensions == {"AutoScalingGroupName": "shop"}
    assert ("shop", "group_capacity") not in alarms(store)  # the group does not publish it


def test_members_can_have_alarms_too(ec2, scaling, run, store):
    group(ec2, scaling)
    run("include_group_members: true")
    assert len(names(store)) == 3
    only_shop = 'select: { include: [{ name: ["shop"] }] }'
    launch(ec2)
    run(f"include_group_members: true\n{only_shop}")
    assert len(names(store)) == 3
    run()  # switched off again
    assert len([n for n in names(store) if n.startswith("i-")]) == 1


@pytest.mark.parametrize("obsolete", ["delete", "report"])
def test_a_replaced_member(ec2, scaling, run, store, obsolete):
    group(ec2, scaling, size=1)
    members = "include_group_members: true"
    run(members)
    [member] = names(store) - {"shop"}
    ec2.terminate_instances(InstanceIds=[member])
    report = run(members, ResourceKey("instance", member), obsolete)
    assert len(report.deleted) == (4 if obsolete == "delete" else 0)
    assert len(report.obsolete) == (4 if obsolete == "report" else 0)
    assert (member in names(store)) == (obsolete == "report")
    assert "shop" in names(store)


def test_group_capacity_when_the_group_publishes_it(ec2, scaling, aws, run, store):
    group(ec2, scaling)

    def enable(parsed, **_):
        for item in parsed["AutoScalingGroups"]:
            item["EnabledMetrics"] = [
                {"Metric": m} for m in ("GroupInServiceCapacity", "GroupDesiredCapacity")
            ]

    aws.events.register("after-call.auto-scaling.DescribeAutoScalingGroups", enable)
    run()
    found = alarms(store)["shop", "group_capacity"]
    assert found.namespace == "AWS/AutoScaling"
    assert found.inputs == {"a": "GroupInServiceCapacity", "b": "GroupDesiredCapacity"}


def test_a_group_being_deleted_is_gone(ec2, scaling, aws, run, store):
    group(ec2, scaling)
    run()

    def deleting(parsed, **_):
        for item in parsed["AutoScalingGroups"]:
            item["Status"] = "Delete in progress"

    aws.events.register("after-call.auto-scaling.DescribeAutoScalingGroups", deleting)
    run(only=ResourceKey("group", "shop"))
    assert names(store) == set()


def test_checking_one_group_leaves_a_similar_name_alone(ec2, scaling, run, store):
    group(ec2, scaling, "shop")
    group(ec2, scaling, "shop/web")
    run()
    assert run(only=ResourceKey("group", "shop")).deleted == []
    assert names(store) == {"shop", "shop/web"}


def test_stopping_keeps_alarms_and_terminating_does_not(ec2, run, store):
    one, two = launch(ec2), launch(ec2, "db")
    run()
    ec2.stop_instances(InstanceIds=[one])
    assert run().writes == 0
    ec2.terminate_instances(InstanceIds=[one])
    run()
    assert names(store) == {two}


def test_one_instance_alone(ec2, aws, run, store):
    one, _ = launch(ec2), launch(ec2, "db")
    run(only=ResourceKey("instance", one))
    assert names(store) == {one}
    service = Ec2(Clients(HOME.account, aws))
    assert service.get_resource(HOME, ResourceKey("instance", "i-0123456789abcdef0")) is None
    assert service.get_resource(HOME, ResourceKey("group", "none")) is None


def test_a_refused_lookup_is_not_a_missing_instance(ec2, aws):
    def refuse(**_):
        raise ClientError({"Error": {"Code": "UnauthorizedOperation", "Message": "no"}}, "D")

    aws.events.register("before-call.ec2.DescribeInstances", refuse)
    with pytest.raises(ClientError):
        Ec2(Clients(HOME.account, aws)).get_resource(HOME, ResourceKey("instance", "i-1"))


def test_choosing_by_name_tag_or_id(ec2, run, store):
    web, db = launch(ec2), launch(ec2, "db")
    run('select: { include: [{ name: ["we*"] }] }')
    assert names(store) == {web}
    run(f"select: {{ include: [{{ name: [{db}] }}] }}")
    assert names(store) == {db}


def test_custom_alarms_on_instances_and_groups(ec2, scaling, run, store):
    group(ec2, scaling)
    one = launch(ec2)
    alarm = 'statistic: Average, comparison: ">", threshold: 1'
    run(
        f"custom_alarms: {{ out: {{ metric: NetworkOut, {alarm} }}, "
        f"size: {{ metric: GroupTotalInstances, level: group, {alarm} }} }}"
    )
    found = alarms(store)
    assert found[one, "out"].namespace == "AWS/EC2"
    assert found["shop", "size"].namespace == "AWS/AutoScaling"
    assert ("shop", "out") not in found
