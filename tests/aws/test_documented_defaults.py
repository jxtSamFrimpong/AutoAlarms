"""The code, the config schemas and the user guide must agree on alarms and defaults."""

import json
import re
from pathlib import Path

import pytest

from autoalarms.providers.aws.services import (
    agent_metrics,
    ec2_rules,
    elasticache_rules,
    msk_rules,
    opensearch_rules,
    rds_rules,
)

ROOT = Path(__file__).parents[2]
SERVICES = {
    "RDS": rds_rules.DEFINITIONS,
    "MSK": msk_rules.DEFINITIONS,
    "EC2": ec2_rules.DEFINITIONS + agent_metrics.DEFINITIONS,
    "ElastiCache": elasticache_rules.DEFINITIONS,
    "OpenSearch": opensearch_rules.DEFINITIONS,
}


@pytest.mark.parametrize("service", SERVICES)
def test_schema(service):
    schema = json.loads(
        (ROOT / f"src/autoalarms/schemas/{service.lower()}.schema.json").read_text()
    )
    described = {
        name: float(re.search(r"Default (-?\d+)", rule["description"])[1])
        for name, rule in schema["$defs"]["rules"]["properties"].items()
    }
    assert described == {d.id: d.threshold for d in SERVICES[service]}


@pytest.mark.parametrize("service", SERVICES)
def test_user_guide(service):
    text = (ROOT / "docs/references/config.md").read_text()
    section = text.split(f"### {service} alarms\n")[1].split("\n#")[0]
    rows = re.findall(r"^\| `(\w+)` \| [^|]+ \| (-?[\d,]+)", section, re.M)
    documented = {name: float(value.replace(",", "")) for name, value in rows}
    assert documented == {d.id: d.threshold for d in SERVICES[service]}
