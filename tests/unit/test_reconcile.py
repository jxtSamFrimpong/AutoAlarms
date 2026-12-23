import pytest
from fakes import AWAY, HOME, FakeCloud, database

from autoalarms.core.config import parse
from autoalarms.core.models import ResourceKey
from autoalarms.core.reconcile import reconcile

DELETE = "reconcile: { obsolete_alarms: delete }\n"


def configure(top="", rds="", enabled="true"):
    return parse(
        {
            "autoalarms.yaml": f"version: 1\nregions: [eu-west-1]\n{top}",
            "rds.yaml": f"version: 1\nenabled: {enabled}\n{rds}",
        }
    )


def alarm(resource, rule="cpu", severity="critical"):
    return f"autoalarms/rds/instance/{resource}/{rule}/{severity}"


def both(resource):
    return [alarm(resource), alarm(resource, "memory_free")]


def run(cloud, config=None, target=HOME, only=None):
    cloud.calls.clear()
    only = ResourceKey("instance", only) if only else None
    return reconcile(config or configure(), cloud, cloud, target, only)


@pytest.fixture
def cloud():
    """Two databases whose alarms already exist."""
    cloud = FakeCloud(database("a"), database("b"))
    run(cloud)
    return cloud


# Creating and updating


def test_first_run_creates_and_second_run_writes_nothing():
    cloud = FakeCloud(database("a"), database("b"))
    assert run(cloud).created == both("a") + both("b")
    second = run(cloud)
    assert cloud.writes == []
    assert (second.writes, len(second.unchanged)) == (0, 4)


def test_changed_threshold_updates_the_same_alarm(cloud):
    report = run(cloud, configure(rds="alarms: { cpu: { threshold: 70 } }"))
    assert report.updated == [alarm("a"), alarm("b")]
    assert len(cloud.alarms) == 4


def test_hand_edit_is_corrected(cloud):
    cloud.change_alarm(alarm("a"), threshold=5)
    assert run(cloud).updated == [alarm("a")]
    assert cloud.alarms[HOME, alarm("a")].spec.threshold == 90


def test_one_failed_write_does_not_stop_the_others():
    cloud = FakeCloud(database("a"), database("b"))
    cloud.fail_put = {alarm("a")}
    report = run(cloud)
    assert report.created == [alarm("a", "memory_free"), *both("b")]
    assert report.problems == [f"{alarm('a')}: could not be written: RuntimeError: throttled"]
    cloud.fail_put = set()
    assert run(cloud).created == [alarm("a")]


# Obsolete alarms


def test_obsolete_alarms_are_only_reported_by_default(cloud):
    cloud.remove("a")
    report = run(cloud)
    assert report.obsolete == both("a")
    assert cloud.writes == []


def test_delete_mode_removes_them_and_then_settles(cloud):
    cloud.remove("a")
    assert run(cloud, configure(DELETE)).deleted == both("a")
    assert run(cloud, configure(DELETE)).writes == 0


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        (configure(DELETE, "select: { exclude: [{ name: [a] }] }"), both("a")),
        (configure(DELETE, "alarms: { cpu: { enabled: false } }"), [alarm("a"), alarm("b")]),
        (configure(DELETE, enabled="false"), both("a") + both("b")),
    ],
    ids=["resource excluded", "alarm switched off", "service switched off"],
)
def test_alarms_the_config_no_longer_wants_are_obsolete(cloud, config, expected):
    assert run(cloud, config).deleted == expected


def test_too_many_obsolete_alarms_deletes_none(cloud):
    config = configure(DELETE + "safety: { max_deletions_per_run: 3 }\n")
    cloud.remove("a")
    assert len(run(cloud, config).deleted) == 2
    run(cloud)
    cloud.resources[HOME, ResourceKey("instance", "a")] = database("a")
    run(cloud)
    cloud.resources.clear()
    report = run(cloud, config)
    assert len(report.obsolete) == 4
    assert "none were deleted" in report.problems[0]
    assert cloud.writes == []


def test_failed_delete_is_reported(cloud):
    cloud.remove("a")
    cloud.fail["delete"] = RuntimeError("denied")
    report = run(cloud, configure(DELETE))
    assert (report.deleted, report.obsolete) == ([], both("a"))
    assert report.problems == ["obsolete alarms could not be deleted: RuntimeError: denied"]


# Never delete on doubt


@pytest.mark.parametrize("method", ["list_resources", "list_alarms"])
def test_failed_listing_changes_nothing(cloud, method):
    cloud.resources.clear()
    cloud.fail[method] = RuntimeError("throttled")
    report = run(cloud, configure(DELETE))
    assert cloud.writes == []
    assert "nothing was changed: RuntimeError: throttled" in report.problems[0]


def test_failed_lookup_of_one_resource_changes_nothing(cloud):
    cloud.remove("a")
    cloud.fail["get_resource"] = RuntimeError("throttled")
    run(cloud, configure(DELETE), only="a")
    assert cloud.writes == []


def test_incomplete_listing_still_creates_but_never_deletes(cloud):
    cloud.remove("a")
    cloud.resources[HOME, ResourceKey("instance", "c")] = database("c")
    cloud.complete = False
    report = run(cloud, configure(DELETE))
    assert (report.created, report.deleted, report.obsolete) == (both("c"), [], [])


def test_resource_that_is_not_ready_keeps_its_alarms(cloud):
    cloud.creating = {"a"}
    report = run(cloud, configure(DELETE))
    assert report.not_ready == [ResourceKey("instance", "a")]
    assert cloud.writes == []


def test_contradictory_settings_on_one_resource_leave_it_alone(cloud):
    rds = """
alarms: { cpu: { threshold: 95 } }
overrides:
  - match: { name: [a] }
    alarms: { cpu: { datapoints_to_alarm: 9 } }
"""
    report = run(cloud, configure(DELETE, rds))
    assert report.updated == [alarm("b")]
    assert report.problems == ["a: cpu: datapoints_to_alarm must not exceed evaluation_periods"]
    assert len(cloud.alarms) == 4


def test_unexpected_error_on_one_resource_leaves_it_alone(cloud, monkeypatch):
    rules = cloud.rules

    def broken(resource):
        if resource.name == "a":
            raise ValueError("odd shape")
        return rules(resource)

    monkeypatch.setattr(cloud, "rules", broken)
    report = run(cloud, configure(DELETE))
    assert report.problems == ["a: ValueError: odd shape"]
    assert cloud.writes == []


def test_alarms_are_listed_before_resources(cloud):
    run(cloud)
    assert [c[0] for c in cloud.calls] == ["list_alarms", "list_resources"]


# Only our own alarms


def test_alarm_that_is_not_ours_is_never_touched(cloud):
    cloud.change_alarm(alarm("a"), owned=False, threshold=1)
    cloud.change_alarm(alarm("b"), owned=False)
    cloud.remove("b")
    report = run(cloud, configure(DELETE))
    assert report.problems == [f"{alarm('a')}: an alarm with this name exists but is not ours"]
    assert report.deleted == [alarm("b", "memory_free")]


# Scope


def test_single_resource_run_ignores_the_others(cloud):
    cloud.remove("a")
    cloud.remove("b")
    assert run(cloud, configure(DELETE), only="a").deleted == both("a")
    assert [n for _, n in cloud.alarms] == both("b")


def test_similar_names_are_different_resources():
    cloud = FakeCloud(database("prod"), database("prod-2"))
    run(cloud)
    cloud.remove("prod")
    assert run(cloud, configure(DELETE)).deleted == both("prod")
    assert [n for _, n in cloud.alarms] == both("prod-2")


def test_deleting_one_resource_spares_a_longer_name():
    cloud = FakeCloud(database("prod"), database("prod-2"))
    run(cloud)
    cloud.resources.clear()
    assert run(cloud, configure(DELETE), only="prod").deleted == both("prod")
    assert [n for _, n in cloud.alarms] == both("prod-2")


def test_regions_are_independent():
    cloud = FakeCloud(database("a"), database("a", AWAY))
    run(cloud)
    run(cloud, target=AWAY)
    cloud.resources = {k: r for k, r in cloud.resources.items() if k[0] == AWAY}
    run(cloud, configure(DELETE))
    assert {t for t, _ in cloud.alarms} == {AWAY}


# Skipping


@pytest.mark.parametrize(
    "skip",
    [
        "{ name: ['*/a/cpu/*'] }",
        "{ metrics: [CPU], dimensions: { DB: [a] } }",
        "{ dimensions: { DB: [a] }, tags: { keep: ['yes', 'true'] } }",
    ],
)
def test_skipped_alarm_is_neither_updated_nor_deleted(cloud, skip):
    config = configure(f"reconcile: {{ obsolete_alarms: delete, skip: [{skip}] }}")
    cloud.change_alarm(alarm("a"), threshold=5, tags={"keep": "yes"})
    report = run(cloud, config)
    assert report.skipped == [alarm("a")]
    assert cloud.writes == []
    cloud.remove("a")
    report = run(cloud, config)
    assert report.skipped == [alarm("a")]
    assert report.deleted == [alarm("a", "memory_free")]


def test_skipped_alarm_is_not_created():
    cloud = FakeCloud(database("a"))
    report = run(cloud, configure("reconcile: { skip: [{ metrics: ['MEM*'] }] }"))
    assert (report.created, report.skipped) == ([alarm("a")], [alarm("a", "memory_free")])


def test_skip_needs_every_condition(cloud):
    config = configure("reconcile: { skip: [{ metrics: [CPU], dimensions: { Other: ['*'] } }] }")
    assert run(cloud, config).skipped == []


# Dry run


def test_dry_run_reports_everything_and_writes_nothing(cloud):
    cloud.remove("a")
    cloud.resources[HOME, ResourceKey("instance", "c")] = database("c")
    cloud.change_alarm(alarm("b"), threshold=5)
    report = run(cloud, configure(DELETE + "safety: { dry_run: true }\n"))
    assert report.dry_run
    assert (report.created, report.updated, report.deleted) == (both("c"), [alarm("b")], both("a"))
    assert cloud.writes == []
