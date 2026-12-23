"""The published config schemas accept the examples and reject common mistakes."""

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).parents[2]
SCHEMAS = ROOT / "src/autoalarms/schemas"
EXAMPLES = sorted((ROOT / "config/examples").glob("*.yaml"))
INVALID = sorted((ROOT / "tests/fixtures/invalid_config").glob("*.yaml"))

# Where each invalid file must fail, so a file cannot pass by failing for another reason.
EXPECTED_PATH = {
    "rds.unknown_rule": ["alarms"],
    "rds.unquoted_boolean_tag": ["select", "include", 0, "tags", "monitored", 0],
    "rds.threshold_as_text": ["alarms", "cpu", "threshold"],
    "rds.empty_match": ["select", "exclude", 0],
    "rds.unknown_engine": ["select", "include", 0, "engine", 0],
    "rds.missing_version": [],
    "rds.override_without_change": ["overrides", 0],
    "rds.override_changes_custom_metric": ["overrides", 0, "custom_alarms", "deadlocks"],
    "opensearch.unknown_engine": ["select", "include", 0, "engine", 0],
    "msk.wrong_level": ["custom_alarms", "lag", "level"],
    "autoalarms.inline_webhook": ["channels", "ops"],
    "autoalarms.no_regions": [],
    "autoalarms.unknown_mode": ["reconcile", "obsolete_alarms"],
    "autoalarms.empty_skip": ["reconcile", "skip", 0],
    "autoalarms.telegram_without_chat": ["channels", "ops"],
}


def errors(path: Path) -> list:
    schema = json.loads((SCHEMAS / f"{path.name.split('.')[0]}.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    return list(Draft202012Validator(schema).iter_errors(yaml.safe_load(path.read_text())))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_example_is_valid(path):
    assert errors(path) == []


@pytest.mark.parametrize("path", INVALID, ids=lambda p: p.stem)
def test_mistake_is_rejected_in_the_right_place(path):
    assert [list(e.absolute_path) for e in errors(path)] == [EXPECTED_PATH[path.stem]]


def test_every_expected_mistake_has_a_file():
    assert {p.stem for p in INVALID} == set(EXPECTED_PATH)
