from pathlib import Path

import pytest

from autoalarms.core.config import ConfigError, load_directory, parse
from autoalarms.core.models import Severity

EXAMPLES = Path(__file__).parents[2] / "config/examples"
GLOBAL = "version: 1\nregions: [eu-west-1]\n"
RDS = "version: 1\nenabled: true\n"


def problems(**sources):
    with pytest.raises(ConfigError) as caught:
        parse({f"{name}.yaml": text for name, text in sources.items()})
    return caught.value.problems


def test_smallest_config_uses_defaults():
    config = parse({"autoalarms.yaml": GLOBAL, "rds.yaml": RDS})
    assert (config.max_deletions_per_run, config.dry_run) == (50, False)
    assert config.delete_obsolete is False
    assert config.skip == ()
    assert config.services["rds"].enabled
    assert config.services["rds"].include == ()


def test_full_example_loads_from_a_directory(tmp_path):
    for name in ("autoalarms.yaml", "rds.yaml"):
        (tmp_path / name).write_text((EXAMPLES / name).read_text())
    (tmp_path / "notes.txt").write_text("ignored")
    rds = load_directory(tmp_path).services["rds"]
    assert rds.notify[Severity.WARNING] == ["ops-teams"]  # replaced by the service
    assert rds.reports == ["ops-teams"]
    assert rds.notify[Severity.CRITICAL] == ["ops-teams", "oncall-telegram"]  # kept from global


@pytest.mark.parametrize(
    ("rds", "expected"),
    [
        (
            "alarms: { cpuu: { threshold: 1 } }",
            "alarms: unknown setting 'cpuu', did you mean 'cpu'?",
        ),
        ("alarms: { cpu: { threshold: '80%' } }", "alarms.cpu.threshold: must be a number"),
        ("select: { exclude: [{}] }", "select.exclude[0]: must not be empty"),
        (
            "overrides: [{ match: { name: [a] } }]",
            "overrides[0]: needs 'alarms' or 'custom_alarms'",
        ),
        (
            "overrides: [{ match: { name: [a] }, custom_alarms: { x: { threshold: 1 } } }]",
            "overrides[0].custom_alarms.x: define this alarm in custom_alarms first",
        ),
        (
            "custom_alarms: { cpu: { metric: M, statistic: Sum, comparison: '>', threshold: 1 } }",
            "custom_alarms.cpu: this name belongs to a built-in alarm",
        ),
        (
            "notify: { critical: ['https://example.com/SECRET'] }",
            "notify.critical[0]: not a defined channel (defined: none)",
        ),
    ],
)
def test_problems_name_the_file_and_field(rds, expected):
    assert problems(autoalarms=GLOBAL, rds=RDS + rds + "\n") == [f"rds.yaml: {expected}"]


def test_reports_can_go_somewhere_else():
    top = GLOBAL + "channels: { a: { type: slack, webhook: 'ssm:/a' } }\nnotify: { reports: [a] }\n"
    rds = parse({"autoalarms.yaml": top, "rds.yaml": RDS}).services["rds"]
    assert (rds.reports, dict(rds.notify)) == (["a"], {})


def test_global_limits():
    text = "version: 1\nregions: [eu-west-1, eu-west-1]\nsafety: { max_deletions_per_run: -1 }\n"
    assert problems(autoalarms=text) == [
        "autoalarms.yaml: regions: must not repeat a value",
        "autoalarms.yaml: safety.max_deletions_per_run: must be at least 0",
    ]


def test_every_problem_is_reported_at_once():
    assert len(problems(autoalarms="version: 2\n", rds="enabled: yes please\n")) == 4


def test_unknown_service_and_missing_global_file():
    assert problems(autoalarms=GLOBAL, rdss=RDS) == [
        "rdss.yaml: AutoAlarms has no service called 'rdss'"
    ]
    assert problems(rds=RDS) == ["autoalarms.yaml is missing"]


def test_two_files_for_one_service():
    with pytest.raises(ConfigError, match=r"already configured in rds\.yaml"):
        parse({"autoalarms.yaml": GLOBAL, "rds.yaml": RDS, "rds.yml": RDS})


def test_repeated_keys_are_rejected():
    assert problems(autoalarms=GLOBAL, rds=RDS + "enabled: false\n") == [
        "rds.yaml line 3: 'enabled' appears twice"
    ]


def test_broken_yaml_and_empty_file():
    assert problems(autoalarms=GLOBAL, rds="enabled: [")[0].startswith("rds.yaml line ")
    assert problems(autoalarms=GLOBAL, rds="") == ["rds.yaml: must be a group of settings"]


@pytest.mark.parametrize(
    ("channel", "expected"),
    [
        ("{ type: slack, webhook: 'https://example.com/SECRET' }", "webhook not in the expected"),
        ("{ type: telegram, bot_token: 'SECRET', chat_id: '1' }", "bot_token not in the expected"),
        ("{ type: telegram, bot_token: 'ssm:/a' }", "missing 'chat_id'"),
        ("{ type: pager, webhook: 'SECRET' }", "needs a type"),
        ("{ webhook: 'SECRET' }", "needs a type"),
    ],
)
def test_channel_problems_are_clear_and_never_show_the_secret(channel, expected):
    [problem] = problems(autoalarms=GLOBAL + f"channels: {{ ops: {channel} }}\n")
    assert problem.startswith("autoalarms.yaml: channels.ops: ")
    assert expected in problem
    assert "SECRET" not in problem
