"""An in-memory cloud that can misbehave on demand."""

from dataclasses import replace

from autoalarms.core.models import AlarmSpec, ExistingAlarm, Resource, Rule, Target
from autoalarms.core.ports import Listing, NotReady

HOME = Target("111111111111", "eu-west-1")
AWAY = Target("111111111111", "us-east-1")
OURS = {"managed-by": "autoalarms"}


class FakeCloud:
    """Both ports in one object: a service called rds, and the alarm store."""

    name = "rds"

    def __init__(self, *resources):
        self.resources = {(r.target, r.key): r for r in resources}
        self.alarms = {}
        self.calls = []
        self.fail = {}  # method name -> exception
        self.fail_put = set()  # alarm names
        self.complete = True
        self.creating = set()  # resource names
        self.links = {}  # resource name -> related keys

    def _call(self, method, *details):
        self.calls.append((method, *details))
        if method in self.fail:
            raise self.fail[method]

    @property
    def writes(self):
        return [c for c in self.calls if c[0] in ("put", "delete")]

    def remove(self, name):
        self.resources = {k: r for k, r in self.resources.items() if r.name != name}

    def change_alarm(self, name, target=HOME, *, owned=True, tags=None, **fields):
        alarm = self.alarms[target, name]
        self.alarms[target, name] = ExistingAlarm(
            replace(alarm.spec, **fields), alarm.tags if tags is None else tags, owned
        )

    # Service
    def list_resources(self, target):
        self._call("list_resources")
        return Listing([r for (t, _), r in self.resources.items() if t == target], self.complete)

    def get_resource(self, target, key):
        self._call("get_resource")
        return self.resources.get((target, key))

    def related(self, target, key):
        self._call("related")
        return self.links.get(key.name, [])

    def rules(self, resource):
        if resource.name in self.creating:
            raise NotReady
        return [Rule("cpu", 90, False, 80), Rule("memory_free", 10, True)]

    def build(self, resource, settings, name):
        custom = settings.custom
        return AlarmSpec(
            name=name,
            resource=resource.key,
            metric=custom.metric if custom else settings.rule_id.upper(),
            namespace="AWS/RDS",
            dimensions={"DB": resource.name},
            statistic="Average",
            comparison=">",
            threshold=settings.threshold,
            period=settings.period,
            evaluation_periods=settings.evaluation_periods,
            datapoints_to_alarm=settings.datapoints_to_alarm,
            when_missing="missing",
            severity=settings.severity,
            description="",
        )

    # AlarmStore
    def list_alarms(self, target, prefix):
        self._call("list_alarms")
        return [a for (t, n), a in self.alarms.items() if t == target and n.startswith(prefix)]

    def tags_for(self, target, spec):
        return OURS

    def put(self, target, spec):
        self._call("put", spec.name)
        if spec.name in self.fail_put:
            raise RuntimeError("throttled")
        self.alarms[target, spec.name] = ExistingAlarm(spec, OURS, owned=True)

    def delete(self, target, names):
        self._call("delete", *names)
        for name in names:
            del self.alarms[target, name]


def database(name, target=HOME, kind="instance", **tags):
    return Resource(target, "rds", kind, name, tags, {"engine": "postgres"})
