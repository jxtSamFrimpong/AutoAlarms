"""The Lambda function. It reads events and jobs from the queue and runs them.

Events become jobs on the same queue, so each piece of work is retried on its own.
"""

import json
import logging
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from typing import Any

from autoalarms.core import jobs
from autoalarms.core.config import Config, ConfigError, parse
from autoalarms.core.jobs import Job
from autoalarms.core.models import Target
from autoalarms.core.ports import Service
from autoalarms.core.reconcile import Report, reconcile
from autoalarms.providers.aws.alarms import CloudWatchAlarms
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.events import jobs_from
from autoalarms.providers.aws.services.rds import Rds

logger = logging.getLogger(__name__)

SERVICES: Mapping[str, Callable[[Clients], Service]] = {"rds": Rds}
_BATCH = 10
"""Most messages SQS accepts in one call."""


class TryAgain(Exception):
    """The job failed in a way that may pass. The queue will deliver it again."""


class Worker:
    def __init__(
        self, clients: Clients, home: Target, queue: str, bucket: str, prefix: str
    ) -> None:
        self._clients = clients
        self._home = home
        self._queue = queue
        self._bucket = bucket
        self._prefix = prefix

    def handle(self, body: str, config: Config) -> None:
        """Handle one queue message."""
        message = json.loads(body)
        job = jobs.load(message)
        if job:
            self._run(job, config)
            return
        found = jobs_from(message, self._home.account, config.regions, SERVICES)
        if not found:
            logger.info("ignored event: %s %s", message.get("source"), message.get("detail-type"))
        self._send([(job, 0) for job in found])

    def _run(self, job: Job, config: Config) -> None:
        if job.service not in SERVICES or job.target.region not in config.regions:
            logger.warning("dropped a job the configuration no longer covers: %s", job.dump())
            return
        service = SERVICES[job.service](self._clients)
        report = reconcile(config, service, CloudWatchAlarms(self._clients), job.target, job.only)
        _log(job, report)
        if report.retry:
            raise TryAgain("; ".join(report.problems))

        next_jobs = []
        for key in report.not_ready:
            again = job.check_again(key)
            if again:
                next_jobs.append(again)
            else:
                logger.warning("gave up waiting for %s; the refresh will find it", key.name)
        if job.follow and job.only:
            related = service.related(job.target, job.only)
            next_jobs += [(Job(job.service, job.target, key), 0) for key in related]
        self._send(next_jobs)

    def _send(self, work: Sequence[tuple[Job, int]]) -> None:
        sqs = self._clients.get("sqs", self._home)
        for start in range(0, len(work), _BATCH):
            entries = [
                {"Id": str(i), "MessageBody": job.dump(), "DelaySeconds": delay}
                for i, (job, delay) in enumerate(work[start : start + _BATCH])
            ]
            reply = sqs.send_message_batch(QueueUrl=self._queue, Entries=entries)
            if reply.get("Failed"):
                raise TryAgain(f"{len(reply['Failed'])} jobs could not be queued")

    def load_config(self) -> Config:
        """Read every YAML file directly under the prefix."""
        s3 = self._clients.get("s3", self._home)
        pages = s3.get_paginator("list_objects_v2").paginate(
            Bucket=self._bucket, Prefix=self._prefix, Delimiter="/"
        )
        keys = [item["Key"] for page in pages for item in page.get("Contents", ())]
        return parse(
            {
                key.removeprefix(self._prefix): s3.get_object(Bucket=self._bucket, Key=key)["Body"]
                .read()
                .decode()
                for key in keys
                if key.endswith((".yaml", ".yml"))
            }
        )


def _log(job: Job, report: Report) -> None:
    facts = {k: v for k, v in asdict(report).items() if v and k != "unchanged"}
    facts["unchanged"] = len(report.unchanged)
    level = logging.WARNING if report.problems else logging.INFO
    logger.log(level, "%s", json.dumps({"job": json.loads(job.dump()), "report": facts}))


def handler(event: Mapping[str, Any], context: Any) -> dict[str, Any]:
    """Entry point for Lambda. Returns the messages that should be delivered again."""
    logging.getLogger("autoalarms").setLevel(os.environ.get("AUTOALARMS_LOG_LEVEL", "INFO"))
    account = context.invoked_function_arn.split(":")[4]
    worker = Worker(
        Clients(account),
        Target(account, os.environ["AWS_REGION"]),
        os.environ["AUTOALARMS_QUEUE_URL"],
        os.environ["AUTOALARMS_CONFIG_BUCKET"],
        os.environ.get("AUTOALARMS_CONFIG_PREFIX", ""),
    )
    try:
        config = worker.load_config()
    except ConfigError as error:
        # Trying again cannot help. Uploading a corrected file triggers a full refresh.
        logger.error("the configuration was refused, nothing was changed:\n%s", error)
        return {"batchItemFailures": []}

    failed = []
    for record in event["Records"]:
        try:
            worker.handle(record["body"], config)
        except Exception:
            logger.exception("message %s failed and will be retried", record["messageId"])
            failed.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failed}
