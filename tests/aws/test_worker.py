"""Events in, alarms out: the whole function against moto."""

import json
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest
from botocore.exceptions import ClientError
from conftest import HOME
from kafka_fake import Kafka

from autoalarms.core.jobs import MAX_CHECKS, Job
from autoalarms.core.models import ResourceKey, Target
from autoalarms.notify import channels
from autoalarms.notify.message import Delivery, Message, Tone
from autoalarms.providers.aws import worker
from autoalarms.providers.aws.clients import Clients
from autoalarms.providers.aws.services.rds import Rds

EVENTS = Path(__file__).parents[1] / "fixtures/events"
CONTEXT = SimpleNamespace(
    invoked_function_arn=f"arn:aws:lambda:{HOME.region}:{HOME.account}:function:autoalarms"
)
BUCKET = "autoalarms-settings"
LOGIN = {"MasterUsername": "admin1", "MasterUserPassword": "not-a-secret-1"}


class Deployment:
    """The queue, the config bucket and the function, wired as they will be in AWS."""

    def __init__(self, aws):
        client = lambda name: aws.client(name, region_name=HOME.region)  # noqa: E731
        self.rds, self.sqs, self.s3 = client("rds"), client("sqs"), client("s3")
        self.cloudwatch = client("cloudwatch")
        self.queue = self.sqs.create_queue(QueueName="autoalarms")["QueueUrl"]
        self.s3.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": HOME.region}
        )
        self.configure()

    def configure(
        self,
        top="",
        rds="version: 1\nenabled: true\n",
        regions="eu-west-1",
        mode="reconcile: { obsolete_alarms: delete }\n",
    ):
        files = {
            "autoalarms.yaml": f"version: 1\nregions: [{regions}]\n{mode}{top}",
            "rds.yaml": rds,
            "README.md": "ignored",
        }
        for name, text in files.items():
            self.s3.put_object(Bucket=BUCKET, Key=name, Body=text.encode())

    def send(self, *messages):
        for m in messages:
            body = (EVENTS / f"{m}.json").read_text() if isinstance(m, str) else m.dump()
            self.sqs.send_message(QueueUrl=self.queue, MessageBody=body)
        return self

    def invoke(self):
        """One delivery. Returns the message count and the number that failed."""
        got = self.sqs.receive_message(QueueUrl=self.queue, MaxNumberOfMessages=10)
        records = got.get("Messages", [])
        event = {"Records": [{"messageId": m["MessageId"], "body": m["Body"]} for m in records]}
        failed = {f["itemIdentifier"] for f in worker.handler(event, CONTEXT)["batchItemFailures"]}
        for m in records:
            if m["MessageId"] not in failed:
                self.sqs.delete_message(QueueUrl=self.queue, ReceiptHandle=m["ReceiptHandle"])
        return len(records), len(failed)

    def drain(self):
        for _ in range(20):
            count, failed = self.invoke()
            assert failed == 0
            if not count:
                return self
        raise AssertionError("the queue never emptied")

    def alarms(self):
        """Resource names that have alarms."""
        names = [a["AlarmName"] for a in self.cloudwatch.describe_alarms()["MetricAlarms"]]
        return {n.split("/")[3] for n in names}

    def create(self, name, engine="postgres", **extra):
        if "DBClusterIdentifier" not in extra:
            extra = {"AllocatedStorage": 100, **LOGIN, **extra}
        self.rds.create_db_instance(
            DBInstanceIdentifier=name, Engine=engine, DBInstanceClass="db.r6g.large", **extra
        )


@pytest.fixture
def app(aws, monkeypatch):
    deployment = Deployment(aws)
    monkeypatch.setenv("AWS_REGION", HOME.region)
    monkeypatch.setenv("AUTOALARMS_QUEUE_URL", deployment.queue)
    monkeypatch.setenv("AUTOALARMS_CONFIG_BUCKET", BUCKET)
    return deployment


def test_create_and_delete_events(app):
    app.create("shop")
    app.create("other")
    app.send("rds_instance_created").drain()
    assert app.alarms() == {"shop"}
    app.rds.delete_db_instance(DBInstanceIdentifier="shop", SkipFinalSnapshot=True)
    app.send("rds_instance_created").drain()  # which event arrives does not matter
    assert app.alarms() == set()


def test_refresh_covers_every_region(app, aws):
    app.configure(regions="eu-west-1, us-east-1")
    app.create("shop")
    away = aws.client("rds", region_name="us-east-1")
    away.create_db_instance(
        DBInstanceIdentifier="far",
        Engine="mysql",
        DBInstanceClass="db.m5.large",
        AllocatedStorage=20,
        **LOGIN,
    )
    app.send("schedule").drain()
    assert app.alarms() == {"shop"}
    far = aws.client("cloudwatch", region_name="us-east-1").describe_alarms()["MetricAlarms"]
    assert {a["AlarmName"].split("/")[3] for a in far} == {"far"}


def test_config_change_applies_to_existing_databases(app):
    app.create("shop")
    app.send("schedule").drain()
    app.configure(rds='version: 1\nenabled: true\nselect: { exclude: [{ name: ["shop"] }] }\n')
    app.send("config_uploaded").drain()
    assert app.alarms() == set()


def test_removing_the_service_file_switches_the_service_off(app):
    app.create("shop")
    app.send("schedule").drain()
    app.s3.delete_object(Bucket=BUCKET, Key="rds.yaml")
    app.send("config_uploaded").drain()
    assert app.alarms() == set()


def test_event_for_one_aurora_instance_reaches_its_cluster(app):
    app.rds.create_db_cluster(DBClusterIdentifier="c", Engine="aurora-mysql", **LOGIN)
    app.create("shop", "aurora-mysql", DBClusterIdentifier="c")
    app.create("reader", "aurora-mysql", DBClusterIdentifier="c")
    app.create("unrelated")
    app.send("rds_instance_created").drain()
    assert app.alarms() == {"c", "shop", "reader"}


def test_event_for_a_cluster_reaches_its_instances(app):
    app.rds.create_db_cluster(DBClusterIdentifier="c", Engine="aurora-mysql", **LOGIN)
    app.create("one", "aurora-mysql", DBClusterIdentifier="c")
    app.send("rds_cluster_created").drain()
    assert app.alarms() == {"c", "one"}


def test_msk_event_waits_until_the_cluster_is_ready(app, aws, monkeypatch):
    kafka = Kafka(aws)
    monkeypatch.setattr(worker, "Clients", lambda account: Clients(account, aws))
    app.s3.put_object(Bucket=BUCKET, Key="msk.yaml", Body=b"version: 1\nenabled: true\n")
    kafka.create()
    kafka.states["orders"] = "CREATING"
    waits = []
    send = worker.Worker._send

    def without_waiting(self, work):
        waits.extend(delay for _, delay in work)
        kafka.states["orders"] = "CREATING" if len(waits) < 4 else "ACTIVE"
        send(self, [(item, 0) for item, _ in work])

    monkeypatch.setattr(worker.Worker, "_send", without_waiting)
    app.send("msk_cluster_created").drain()
    assert waits[:4] == [0, 60, 120, 240]
    assert app.alarms() == {"orders"}


def test_refused_config_changes_nothing_and_is_not_retried(app, caplog):
    app.create("shop")
    app.configure(rds="version: 1\nenabled: true\nalarms: { cpuu: { threshold: 1 } }\n")
    assert app.send("schedule").invoke() == (1, 0)
    assert "did you mean 'cpu'" in caplog.text
    assert app.alarms() == set()


CHANNELS = """
channels:
  ops: { type: slack, webhook: "ssm:/autoalarms/slack" }
  phone: { type: telegram, bot_token: "secretsmanager:telegram", chat_id: "42" }
notify: { critical: [ops, phone], warning: [ops] }
"""


@pytest.fixture
def chat(app, aws, monkeypatch):
    """Two channels with stored secrets. Collects (URL, payload) of what is posted."""
    aws.client("ssm", region_name=HOME.region).put_parameter(
        Name="/autoalarms/slack", Value="https://example.com/SLACK", Type="SecureString"
    )
    aws.client("secretsmanager", region_name=HOME.region).create_secret(
        Name="telegram", SecretString="TOKEN"
    )
    app.configure(CHANNELS)
    posted = []
    monkeypatch.setattr(channels, "post", lambda url, payload: posted.append((url, payload)))
    return posted


def test_fired_alarm_reaches_every_channel_for_its_severity(app, chat):
    app.send("alarm_fired").drain()
    assert {url for url, _ in chat} == {
        "https://example.com/SLACK",
        "https://api.telegram.org/botTOKEN/sendMessage",
    }


def test_one_failing_channel_does_not_repeat_the_other(app, chat, monkeypatch):
    def post(url, payload):
        if "telegram" in url:
            raise channels.DeliveryError("the service answered 503", temporary=True)
        chat.append(url)

    monkeypatch.setattr(channels, "post", post)
    app.send("alarm_fired")
    assert app.invoke() == (1, 0)
    assert app.invoke() == (2, 1)
    assert chat == ["https://example.com/SLACK"]


def test_wrong_webhook_is_logged_without_the_secret_and_not_retried(app, chat, monkeypatch, caplog):
    def post(url, payload):
        raise channels.DeliveryError("the service answered 404", temporary=False)

    monkeypatch.setattr(channels, "post", post)
    app.send("alarm_fired").drain()
    assert "channel ops: the service answered 404" in caplog.text
    assert "SLACK" not in caplog.text
    assert "TOKEN" not in caplog.text


def test_obsolete_alarms_are_reported_to_the_warning_channels(app, chat):
    app.create("shop")
    app.send("rds_instance_created").drain()
    assert chat == []
    text = CHANNELS + "reconcile: { obsolete_alarms: report }\n"
    app.configure(text, mode="")
    app.rds.delete_db_instance(DBInstanceIdentifier="shop", SkipFinalSnapshot=True)
    app.send("rds_instance_created").drain()
    [(url, payload)] = chat
    assert url == "https://example.com/SLACK"
    assert "Obsolete alarms, left in place (10)" in str(payload)
    assert app.alarms() == {"shop"}


def test_messages_without_a_destination_are_dropped(app, chat, caplog):
    app.send(Delivery("gone", Message("t", Tone.GOOD))).drain()
    assert "channel gone, which is gone" in caplog.text
    app.s3.delete_object(Bucket=BUCKET, Key="rds.yaml")
    app.send("alarm_fired").drain()
    app.send(muted()).drain()
    assert chat == []


def muted():
    event = json.loads((EVENTS / "alarm_fired.json").read_text())
    event["detail"]["muteDetail"] = {"mutedByArn": "arn"}
    return SimpleNamespace(dump=lambda: json.dumps(event))


def refuse(operation, monkeypatch, code="Throttling"):
    from botocore.client import BaseClient

    original = BaseClient._make_api_call

    def call(self, name, params):
        if name == operation:
            raise ClientError({"Error": {"Code": code, "Message": "slow down"}}, name)
        return original(self, name, params)

    monkeypatch.setattr(BaseClient, "_make_api_call", call)


@pytest.mark.parametrize("operation", ["DescribeAlarms", "PutMetricAlarm", "DescribeDBInstances"])
def test_failed_job_is_retried_alone(app, monkeypatch, operation):
    app.create("shop")
    key = ResourceKey("instance", "shop")
    app.send(Job("rds", HOME, key), "rds_instance_stopped")
    refuse(operation, monkeypatch)
    assert app.invoke() == (2, 1)


def test_failure_to_queue_is_retried(app, monkeypatch):
    app.send("schedule")
    from botocore.client import BaseClient

    original = BaseClient._make_api_call

    def call(self, name, params):
        if name == "SendMessageBatch":
            return {"Failed": [{"Id": "0"}]}
        return original(self, name, params)

    monkeypatch.setattr(BaseClient, "_make_api_call", call)
    assert app.invoke() == (1, 1)


def test_unreadable_message_is_left_for_the_dead_letter_queue(app):
    app.sqs.send_message(QueueUrl=app.queue, MessageBody="not json")
    assert app.invoke() == (1, 1)


def test_database_that_is_not_ready_is_checked_later(app, monkeypatch, caplog):
    app.create("shop")
    describe = Rds._describe
    monkeypatch.setattr(
        Rds,
        "_describe",
        lambda self, *a: {**describe(self, *a), "DBInstanceStatus": "creating"},
    )
    sent = []
    send = worker.Worker._send
    monkeypatch.setattr(worker.Worker, "_send", lambda self, w: sent.extend(w) or send(self, w))
    key = ResourceKey("instance", "shop")
    app.send(Job("rds", HOME, key)).invoke()
    assert sent == [(Job("rds", HOME, key, checks=1), 60)]  # and no report yet

    sent.clear()
    app.send(Job("rds", HOME, key, checks=MAX_CHECKS)).invoke()
    assert sent == []
    assert "gave up waiting for shop" in caplog.text


def test_job_for_a_region_no_longer_configured_is_dropped(app, caplog):
    assert app.send(Job("rds", Target(HOME.account, "us-east-1"))).invoke() == (1, 0)
    assert "no longer covers" in caplog.text


def test_report_is_logged_as_json(app, caplog):
    app.create("shop")
    with caplog.at_level(logging.INFO, "autoalarms"):
        app.send(Job("rds", HOME)).invoke()
    [line] = [r.message for r in caplog.records if r.message.startswith('{"job"')]
    report = json.loads(line)["report"]
    assert (len(report["created"]), report["unchanged"]) == (10, 0)
