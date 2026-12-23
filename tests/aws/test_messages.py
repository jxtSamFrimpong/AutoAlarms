import json
from pathlib import Path

import pytest

from autoalarms.core.jobs import Job
from autoalarms.core.models import ResourceKey, Severity, Target
from autoalarms.core.reconcile import Report
from autoalarms.notify.message import Tone
from autoalarms.providers.aws.messages import about_alarm, about_run

EVENT = Path(__file__).parents[1] / "fixtures/events/alarm_fired.json"
JOB = Job("rds", Target("123456789012", "eu-west-1"))


def event(now="ALARM", before="OK", **detail):
    data = json.loads(EVENT.read_text())
    data["detail"]["state"]["value"] = now
    data["detail"]["previousState"]["value"] = before
    data["detail"].update(detail)
    return data


def test_an_alarm_that_fired():
    service, severity, message = about_alarm(event(), "autoalarms")
    assert (service, severity) == ("rds", Severity.CRITICAL)
    assert (message.title, message.tone) == ("shop: cpu alarm", Tone.CRITICAL)
    assert message.text.startswith("shop: CPU has been busy")
    assert "5 out of the last 5" in message.text
    assert dict(message.facts)["Region"] == "eu-west-1"
    assert dict(message.facts)["Account"] == "123456789012"
    assert message.link.endswith("alarm/autoalarms%2Frds%2Finstance%2Fshop%2Fcpu%2Fcritical")


def test_an_alarm_that_recovered():
    _, severity, message = about_alarm(event("OK", "ALARM"), "autoalarms")
    assert (severity, message.tone) == (Severity.CRITICAL, Tone.GOOD)
    assert message.title == "shop: cpu is back to normal"


@pytest.mark.parametrize(
    "quiet",
    [
        event("OK", "INSUFFICIENT_DATA"),
        event("INSUFFICIENT_DATA", "ALARM"),
        event(alarmName="someone-elses-alarm"),
        event(alarmName="autoalarms/short"),
        event(alarmName="other-prefix/rds/instance/shop/cpu/critical"),
        event(muteDetail={"mutedByArn": "arn"}),
        {**event(), "detail-type": "CloudWatch Alarm Configuration Change"},
    ],
    ids=["first data", "no data", "not ours", "not our format", "other prefix", "muted", "edited"],
)
def test_nothing_to_say(quiet):
    assert about_alarm(quiet, "autoalarms") is None


def test_resource_names_may_contain_slashes():
    slashed = event(alarmName="autoalarms/rds/instance/a/b/cpu/warning")
    assert about_alarm(slashed, "autoalarms")[2].title == "a/b: cpu alarm"


def test_no_link_for_regions_with_their_own_console():
    assert about_alarm({**event(), "region": "cn-north-1"}, "autoalarms")[2].link == ""


def test_quiet_runs_send_nothing():
    assert about_run(JOB, Report(created=["a"], updated=["b"], skipped=["c"])) is None


def test_run_report():
    only = Job("rds", JOB.target, ResourceKey("instance", "shop"))
    message = about_run(only, Report(obsolete=[f"a{i}" for i in range(12)], problems=["odd"]))
    assert message.title == "AutoAlarms report: rds, instance shop"
    assert message.tone is Tone.WARNING
    assert "Problems (1):\n- odd" in message.text
    assert "left in place (12):\n- a0\n" in message.text
    assert message.text.endswith("- and 2 more, listed in the log")


def test_deletions_and_dry_run():
    done = about_run(JOB, Report(deleted=["a"]))
    assert (done.tone, done.text) == (Tone.GOOD, "Deleted obsolete alarms (1):\n- a")
    assert "Would delete (dry run) (1)" in about_run(JOB, Report(deleted=["a"], dry_run=True)).text
