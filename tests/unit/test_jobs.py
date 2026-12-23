import json

import pytest

from autoalarms.core.jobs import MAX_CHECKS, Job, load
from autoalarms.core.models import ResourceKey, Target

HOME = Target("1", "eu-west-1")
KEY = ResourceKey("instance", "db1")


@pytest.mark.parametrize("job", [Job("rds", HOME), Job("rds", HOME, KEY, follow=True, checks=3)])
def test_jobs_survive_the_queue(job):
    assert load(json.loads(job.dump())) == job


@pytest.mark.parametrize("message", [{}, [], "text", None, {"source": "aws.rds"}])
def test_other_messages_are_not_jobs(message):
    assert load(message) is None


def test_checks_wait_longer_each_time_and_then_stop():
    job, delays = Job("rds", HOME, KEY, follow=True), []
    while again := job.check_again():
        job, delay = again
        delays.append(delay)
    assert len(delays) == MAX_CHECKS
    assert delays == sorted(delays)
    assert max(delays) == 900  # the most SQS allows
    assert (job.only, job.follow) == (KEY, True)  # the whole job is repeated
