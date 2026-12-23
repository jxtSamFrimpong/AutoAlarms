import pytest

from autoalarms.core.models import Resource, Target
from autoalarms.core.selectors import is_covered, matches


def db(name="orders-db", region="eu-west-1", engine="postgres", **tags):
    return Resource(Target("1", region), "rds", "instance", name, tags, {"engine": engine})


@pytest.mark.parametrize(
    ("match", "expected"),
    [
        ({"name": ["orders-db"]}, True),
        ({"name": ["orders"]}, False),
        ({"name": ["orders-*"]}, True),
        ({"name": ["order?-db"]}, True),
        ({"name": ["Orders-*"]}, False),
        ({"name": ["x", "orders-*"]}, True),
        ({"name": ["[o]rders-db"]}, False),
        ({"tags": {"env": ["prod"]}}, True),
        ({"tags": {"env": ["dev", "prod"]}}, True),
        ({"tags": {"env": ["PROD"]}}, False),
        ({"tags": {"env": ["*"]}}, True),
        ({"tags": {"team": ["*"]}}, False),
        ({"tags": {"env": ["prod"], "team": ["core"]}}, False),
        ({"engine": ["mysql", "postgres"]}, True),
        ({"engine": ["mysql"]}, False),
        ({"regions": ["eu-west-1"]}, True),
        ({"regions": ["us-east-1"]}, False),
        ({"name": ["orders-*"], "engine": ["mysql"]}, False),
    ],
)
def test_matching(match, expected):
    assert matches(match, db(env="prod")) is expected


def test_a_name_never_matches_a_longer_name():
    assert not matches({"name": ["prod"]}, db("prod-2"))


def test_no_include_covers_everything():
    assert is_covered([], [], db())


def test_any_include_entry_is_enough():
    include = [{"name": ["other"]}, {"engine": ["postgres"]}]
    assert is_covered(include, [], db())
    assert not is_covered(include[:1], [], db())


def test_exclude_beats_include():
    assert not is_covered([{"name": ["orders-db"]}], [{"name": ["orders-*"]}], db())


def test_opt_out_tag_beats_everything():
    assert not is_covered([{"name": ["orders-db"]}], [], db(autoalarms="ignore"))
    assert is_covered([], [], db(autoalarms="yes"))
