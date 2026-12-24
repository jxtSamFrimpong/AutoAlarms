"""What a new user meets first: the first-run example, and the summary to share."""

import json
import logging
import sys
from pathlib import Path

from autoalarms.core.config import load_directory
from autoalarms.core.jobs import Job
from autoalarms.core.models import ResourceKey, Target
from autoalarms.core.reconcile import Report
from autoalarms.providers.aws import worker

ROOT = Path(__file__).parents[2]
sys.path.append(str(ROOT / "scripts"))
from summary import summarise  # noqa: E402

ACCOUNT = "111122223333"


def test_the_first_run_covers_everything_and_changes_nothing():
    config = load_directory(ROOT / "examples/first-run/config")
    assert config.dry_run
    assert not config.delete_obsolete
    assert not config.channels
    assert set(config.services) == set(worker.SERVICES)
    assert all(service.enabled for service in config.services.values())


def lines(caplog, service, **facts):
    """Exactly what the worker logs."""
    caplog.clear()
    with caplog.at_level(logging.INFO):
        worker._log(Job(service, Target(ACCOUNT, "eu-west-1")), Report(dry_run=True, **facts))
    return [f"2026-12-24T10:00:00 [INFO] {r.getMessage()}" for r in caplog.records]


def test_the_summary_counts_and_hides_names(caplog):
    alarms = [
        "autoalarms/ec2/instance/i-0123456789abcdef0/cpu/critical",
        "autoalarms/ec2/instance/i-0123456789abcdef0/disk:/data/disk_used/critical",
        "autoalarms/ec2/group/shop/web/cpu/critical",
    ]
    log = lines(
        caplog,
        "ec2",
        created=alarms,
        not_ready=[ResourceKey("instance", "i-0aaaaaaaaaaaaaaaa")],
        problems=[f"shop/web: AccessDenied for arn:aws:iam::{ACCOUNT}:role/x"],
    )
    log += lines(caplog, "ec2", created=alarms)  # a second look at the same things
    log += ["[ERROR] AccessDenied: i-0bbbbbbbbbbbbbbbb", "START RequestId: 1", '{"job": broken']
    text = summarise(log)
    assert "Dry run: nothing was changed." in text
    assert "ec2: 2 runs\n  created: 3 (cpu/critical 2, disk_used/critical 1)" in text
    assert "1 x <group 2>: AccessDenied for arn:aws:iam::<account>:role/x" in text
    assert "AccessDenied: <instance>" in text
    for secret in (ACCOUNT, "shop", "i-0"):
        assert secret not in text


def test_the_summary_of_a_real_run_does_not_claim_to_be_dry():
    job = {"service": "rds"}
    assert summarise([json.dumps({"job": job, "report": {}})]).startswith("Not a dry run.")
