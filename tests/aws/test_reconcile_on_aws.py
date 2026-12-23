"""The engine and the CloudWatch store together. Only the RDS service itself is simulated."""

from conftest import HOME
from fakes import FakeCloud, database

from autoalarms.core.config import parse
from autoalarms.core.reconcile import reconcile


def configure(rds="", mode="delete"):
    return parse(
        {
            "autoalarms.yaml": "version: 1\nregions: [eu-west-1]\n"
            f"reconcile: {{ obsolete_alarms: {mode} }}\n",
            "rds.yaml": f"version: 1\nenabled: true\n{rds}",
        }
    )


def test_the_whole_life_of_a_resource(store, calls):
    service = FakeCloud(database("a", HOME), database("b", HOME))

    def run(config=None):
        calls.clear()
        return reconcile(config or configure(), service, store, HOME)

    assert len(run().created) == 4
    run()
    assert calls.writes == []

    changed = configure("alarms: { cpu: { threshold: 70 } }")
    assert len(run(changed).updated) == 2
    run(changed)
    assert calls.writes == []

    service.remove("a")
    assert len(run(configure("alarms: { cpu: { threshold: 70 } }", "report")).obsolete) == 2
    assert calls.writes == []
    assert len(run(changed).deleted) == 2
    assert len(run(changed).unchanged) == 2
    assert calls.writes == []
