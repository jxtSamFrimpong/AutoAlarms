"""Deploy the module to an emulated AWS, then use it as a person would.

Needs Terraform, and the package from scripts/package.py for this machine's architecture.
Run with: make test-deploy
"""

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

import boto3
import pytest
from moto.server import ThreadedMotoServer

from autoalarms.providers.aws.events import (
    ELASTICACHE_CALLS,
    GROUP_CALLS,
    INSTANCE_STATES,
    MSK_CALLS,
    OPENSEARCH_CALLS,
    RDS_EVENT_IDS,
)

ROOT = Path(__file__).parents[2]
MODULE = ROOT / "deploy/aws/terraform"
EVENTS = ROOT / "tests/fixtures/events"
ACCOUNT = "123456789012"
HOME, AWAY = "eu-west-1", "us-east-1"
SERVICES = "cloudwatch events iam lambda logs rds s3 secretsmanager sns sqs ssm sts"
# IAM names a few actions differently from the operations they allow.
IAM_NAMES = {
    "resourcegroupstaggingapi:GetResources": "tag:GetResources",
    "s3:ListObjectsV2": "s3:ListBucket",
    "sqs:SendMessageBatch": "sqs:SendMessage",
}

pytestmark = [
    pytest.mark.skipif(not shutil.which("terraform"), reason="Terraform is not installed"),
    pytest.mark.filterwarnings("ignore"),  # from moto's web server
]


class Deployment:
    def __init__(self, folder, package, endpoint):
        self.folder, self.package = folder, package
        self.env = {
            **os.environ,
            "AWS_ACCESS_KEY_ID": "testing",
            "AWS_SECRET_ACCESS_KEY": "testing",
            "AWS_ENDPOINT_URL": endpoint,
            "AWS_REGION": HOME,
            "AWS_DEFAULT_REGION": HOME,
        }
        self.config = folder / "config"
        shutil.copytree(ROOT / "examples/aws/config", self.config)
        endpoints = "\n".join(f'    {s} = "{endpoint}"' for s in SERVICES.split())
        (folder / "main.tf").write_text(f"""
provider "aws" {{
  region                      = "{HOME}"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true
  endpoints {{
{endpoints}
  }}
}}

module "autoalarms" {{
  source     = "{MODULE}"
  config_dir = "${{path.module}}/config"
  package    = "{package}"
}}

output "all" {{ value = module.autoalarms }}
""")

    def terraform(self, *args, ok=(0,)):
        done = subprocess.run(
            ["terraform", *args], cwd=self.folder, env=self.env, capture_output=True, text=True
        )
        assert done.returncode in ok, done.stdout + done.stderr
        return done

    def apply(self):
        self.terraform("apply", "-auto-approve", "-input=false", "-no-color")
        self.outputs = json.loads(self.terraform("output", "-json").stdout)["all"]["value"]

    def client(self, service, region=HOME):
        return boto3.client(
            service,
            region_name=region,
            endpoint_url=self.env["AWS_ENDPOINT_URL"],
            aws_access_key_id="testing",
            aws_secret_access_key="testing",
        )

    def happen(self, name, region=HOME, **replace):
        """Publish one of the sample events, as AWS would."""
        text = (EVENTS / f"{name}.json").read_text().replace(HOME, region)
        for old, new in replace.items():
            text = text.replace(old, new)
        event = json.loads(text)
        entry = {
            "Source": event["source"],
            "DetailType": event["detail-type"],
            "Detail": json.dumps(event["detail"]),
            "Resources": event["resources"],
        }
        reply = self.client("events", region).put_events(Entries=[entry])
        assert reply["FailedEntryCount"] == 0

    def work(self):
        """Run the packaged function, with the settings Terraform gave it."""
        name = self.outputs["function_name"]
        function = self.client("lambda").get_function(FunctionName=name)["Configuration"]
        self.env.update(function["Environment"]["Variables"], PYTHONPATH=str(self.unpacked))
        done = subprocess.run(
            [sys.executable, Path(__file__).with_name("invoke.py"), self.unpacked, ACCOUNT],
            env=self.env,
            capture_output=True,
            text=True,
        )
        assert done.returncode == 0, done.stderr
        result = json.loads(done.stdout)
        assert result["failed"] == 0, done.stderr
        return result

    def alarms(self, region=HOME):
        pages = self.client("cloudwatch", region).get_paginator("describe_alarms").paginate()
        names = [a["AlarmName"] for p in pages for a in p["MetricAlarms"]]
        return {n.split("/")[3] for n in names if n.startswith("autoalarms/")}

    def policy(self):
        role = f"{self.outputs['function_name']}-function"
        found = self.client("iam").get_role_policy(RoleName=role, PolicyName="autoalarms")
        return found["PolicyDocument"]["Statement"]


@pytest.fixture(scope="module")
def deployed(tmp_path_factory):
    package = MODULE / "autoalarms-test.zip"
    assert package.exists(), "build it first: make test-deploy"
    server = ThreadedMotoServer(port=0, verbose=False)
    server.start()
    _, port = server.get_host_and_port()
    endpoint = f"http://127.0.0.1:{port}"
    settings = json.dumps({"lambda": {"use_docker": False}}).encode()
    urllib.request.urlopen(f"{endpoint}/moto-api/config", data=settings).close()
    folder = tmp_path_factory.mktemp("deployment")
    app = Deployment(folder, package, endpoint)
    app.unpacked = folder / "function"
    with zipfile.ZipFile(package) as archive:
        archive.extractall(app.unpacked)
    app.client("ssm").put_parameter(
        Name="/autoalarms/slack", Value="https://example.com/hook", Type="SecureString"
    )
    app.terraform("init", "-input=false", "-no-color")
    app.apply()
    app.terraform("plan", "-out=second", "-input=false")
    plan = json.loads(app.terraform("show", "-json", "second").stdout)
    app.changes = {
        c["address"].removeprefix("module.autoalarms.")
        for c in plan["resource_changes"]
        if c["change"]["actions"] != ["no-op"]
    }
    # moto would now take messages off the queue without running anything, so these tests
    # disconnect the function and play Lambda's part.
    functions = app.client("lambda")
    [mapping] = functions.list_event_source_mappings()["EventSourceMappings"]
    app.mapping = mapping
    functions.update_event_source_mapping(UUID=mapping["UUID"], Enabled=False)
    # In moto, unlike AWS, a rule with only a schedule matches every event.
    events = app.client("events")
    [refresh] = events.list_targets_by_rule(Rule="autoalarms-refresh")["Targets"]
    assert refresh["Arn"].endswith(":autoalarms")
    events.remove_targets(Rule="autoalarms-refresh", Ids=[refresh["Id"]])
    yield app
    server.stop()


def create(app, name, region=HOME):
    app.client("rds", region).create_db_instance(
        DBInstanceIdentifier=name,
        Engine="postgres",
        DBInstanceClass="db.m5.large",
        AllocatedStorage=20,
        MasterUsername="admin1",
        MasterUserPassword="not-a-secret-1",
    )


def test_a_second_apply_changes_nothing(deployed):
    # moto reads these two back differently from how they were written; AWS does not.
    assert deployed.changes <= {"aws_s3_bucket_notification.config", "aws_sqs_queue.queue"}


def test_the_queue_feeds_the_function(deployed):
    assert deployed.mapping["FunctionArn"].endswith(":function:autoalarms")
    assert deployed.mapping["EventSourceArn"].endswith(":autoalarms")


def test_events_reach_the_function_and_alarms_appear(deployed):
    deployed.work()  # whatever deploying itself queued
    create(deployed, "shop")
    deployed.happen("rds_instance_stopped")
    assert deployed.work()["handled"] == 0  # the rule lets only useful events through
    deployed.happen("rds_instance_created")
    result = deployed.work()
    assert result["handled"] == 2  # the event, then its job
    assert deployed.alarms() == {"shop"}


def test_events_in_another_region_are_forwarded_and_handled_there(deployed):
    deployed.work()
    create(deployed, "shop", AWAY)
    deployed.happen("rds_instance_created", AWAY)
    assert deployed.work()["handled"] == 2
    assert deployed.alarms(AWAY) == {"shop"}


def test_tag_changes_arrive_in_both_forms(deployed):
    deployed.work()
    for name in ("tag_change", "tags_added_via_cloudtrail"):
        deployed.happen(name)
        assert deployed.work()["handled"] == 2, name
    deployed.happen("tag_change_volume")
    assert deployed.work()["handled"] == 0


def test_events_of_the_other_services_arrive(deployed):
    deployed.work()
    for name in (
        "msk_cluster_created",
        "tag_change_msk",
        "elasticache_group_modified",
        "opensearch_domain_updated",
        "ec2_instance_running",
        "ec2_group_updated",
        "tag_change_ec2",
    ):
        deployed.happen(name)
        assert deployed.work()["handled"] == 2, name


def test_a_fired_alarm_reaches_chat_but_other_alarms_do_not(deployed):
    deployed.work()
    deployed.happen("alarm_fired")
    assert deployed.work()["posted"] == ["https://example.com/hook"]
    deployed.happen("alarm_fired", **{"autoalarms/rds": "other/rds"})
    assert deployed.work()["handled"] == 0


def test_changing_the_config_starts_a_refresh(deployed):
    deployed.work()
    create(deployed, "quiet")
    deployed.client("s3").put_object(
        Bucket=deployed.outputs["config_bucket"],
        Key="rds.yaml",
        Body=b"version: 1\nenabled: true\nalarms: { cpu: { threshold: 70 } }\n",
    )
    assert deployed.work()["handled"] > 0
    assert "quiet" in deployed.alarms()


def test_the_policy_allows_every_call_the_function_makes(deployed):
    create(deployed, "allowed")
    deployed.happen("rds_instance_created", shop="allowed")
    deployed.happen("alarm_fired")
    used = {IAM_NAMES.get(o, o) for o in deployed.work()["used"]}
    actions = [s["Action"] for s in deployed.policy()]
    allowed = {a for s in actions for a in ([s] if isinstance(s, str) else s)}
    assert len(used) > 8
    assert used <= allowed


def test_writes_are_limited_to_our_own_alarms(deployed):
    [own] = [s for s in deployed.policy() if "cloudwatch:DeleteAlarms" in s["Action"]]
    assert own["Resource"].endswith(":alarm:autoalarms/*")
    open_to_all = [s["Action"] for s in deployed.policy() if s["Resource"] == "*"]
    assert not re.search(r":(Put|Delete|Create|Tag|Send)", json.dumps(open_to_all))


def test_other_regions_forward_the_same_events(deployed):
    patterns = {}
    for region in (HOME, AWAY):
        events = deployed.client("events", region)
        rules = events.list_rules(NamePrefix="autoalarms-")["Rules"]
        patterns[region] = {r["Name"]: r.get("EventPattern") for r in rules}
        for rule in rules:
            if region == AWAY:
                [target] = events.list_targets_by_rule(Rule=rule["Name"])["Targets"]
                assert target["Arn"] == f"arn:aws:events:{HOME}:{ACCOUNT}:event-bus/default"
                assert target["RoleArn"].endswith(":role/autoalarms-forward")
    only_home = {"autoalarms-config", "autoalarms-refresh"}
    assert patterns[HOME].keys() - patterns[AWAY].keys() == only_home
    assert all(patterns[HOME][name] == p for name, p in patterns[AWAY].items())


def test_the_rules_and_the_function_agree_on_events():
    text = (MODULE / "events.tf").read_text()

    def calls(start, end):
        return set(re.findall(r'"([A-Z][A-Za-z0-9]+)"', text.split(start)[1].split(end)[0]))

    assert calls("msk = {", "elasticache = {") == MSK_CALLS
    assert calls("elasticache = {", "elasticache-news = {") == ELASTICACHE_CALLS
    assert calls("opensearch = {", "opensearch-news = {") == OPENSEARCH_CALLS
    assert calls("ec2-groups = {", "ec2-tags = {") == GROUP_CALLS
    states = text.split("detail      = { state = [")[1].split("]")[0]
    assert set(re.findall(r'"([a-z-]+)"', states)) == INSTANCE_STATES
    assert set(re.findall(r"RDS-EVENT-\d+", text)) == RDS_EVENT_IDS
