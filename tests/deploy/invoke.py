"""Stand in for Lambda: deliver queue messages to the packaged function until none are left.

Runs in its own process, with the unpacked function package first on the path.
"""

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import boto3
from botocore.session import Session

import autoalarms
from autoalarms.notify import channels
from autoalarms.providers.aws import worker

package, account = sys.argv[1:]
sys.path.append(str(Path(__file__).parents[1]))
import moto_gaps  # noqa: E402

moto_gaps.fill()
assert autoalarms.__file__.startswith(package)
assert sys.modules["yaml"].__file__.startswith(package)
assert sys.modules["jsonschema"].__file__.startswith(package)

operations, posted = set(), []
channels.post = lambda url, payload: posted.append(url)
new_client = Session.create_client


def watched(self, *args, **kwargs):
    client = new_client(self, *args, **kwargs)
    client.meta.events.register(
        "before-call.*",
        lambda model, **_: operations.add(f"{client.meta.service_model.service_name}:{model.name}"),
    )
    return client


Session.create_client = watched
sqs = boto3.client("sqs")
queue = os.environ["AUTOALARMS_QUEUE_URL"]
context = SimpleNamespace(invoked_function_arn=f"arn:aws:lambda:x:{account}:function:autoalarms")
handled = failed = 0
for _ in range(40):
    messages = sqs.receive_message(QueueUrl=queue, MaxNumberOfMessages=10).get("Messages", [])
    if not messages:
        break
    for m in messages:
        event = {"Records": [{"messageId": m["MessageId"], "body": m["Body"]}]}
        failed += len(worker.handler(event, context)["batchItemFailures"])
        handled += 1
        sqs.delete_message(QueueUrl=queue, ReceiptHandle=m["ReceiptHandle"])
operations -= {"sqs:ReceiveMessage"}
print(
    json.dumps({"handled": handled, "failed": failed, "posted": posted, "used": sorted(operations)})
)
