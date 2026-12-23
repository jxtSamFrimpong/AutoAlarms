"""Store alarms in CloudWatch."""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from autoalarms.core.models import AlarmSpec, ExistingAlarm, ResourceKey, Severity, Target
from autoalarms.providers.aws.clients import Clients

OWNED = "autoalarms:managed"
KIND = "autoalarms:resource-kind"
NAME = "autoalarms:resource-name"
SEVERITY = "autoalarms:severity"

_COMPARISONS = {
    ">": "GreaterThanThreshold",
    ">=": "GreaterThanOrEqualToThreshold",
    "<": "LessThanThreshold",
    "<=": "LessThanOrEqualToThreshold",
}
_MISSING = {"ignore": "ignore", "ok": "notBreaching", "alarm": "breaching", "missing": "missing"}
_FROM_COMPARISON = {v: k for k, v in _COMPARISONS.items()}
_FROM_MISSING = {v: k for k, v in _MISSING.items()}

_DELETE_LIMIT = 100
"""Most alarms CloudWatch deletes in one call."""
_READ_TAGS_DIRECTLY = 20
"""Up to this many alarms, asking each for its tags beats searching the whole region."""


class CloudWatchAlarms:
    """Implements the AlarmStore port."""

    def __init__(self, clients: Clients) -> None:
        self._clients = clients

    def list_alarms(self, target: Target, prefix: str) -> list[ExistingAlarm]:
        pages = (
            self._cloudwatch(target)
            .get_paginator("describe_alarms")
            .paginate(AlarmNamePrefix=prefix, AlarmTypes=["MetricAlarm"])
        )
        alarms = [alarm for page in pages for alarm in page["MetricAlarms"]]
        tags = self._tags(target, [a["AlarmArn"] for a in alarms])
        return [_read(alarm, tags[alarm["AlarmArn"]]) for alarm in alarms]

    def tags_for(self, target: Target, spec: AlarmSpec) -> Mapping[str, str]:
        return {
            OWNED: "true",
            KIND: spec.resource.kind,
            NAME: spec.resource.name,
            SEVERITY: str(spec.severity),
        }

    def put(self, target: Target, spec: AlarmSpec) -> None:
        percentile = spec.statistic.startswith("p")
        # No Unit: CloudWatch ignores data in any other unit, so a wrong one silences the alarm.
        self._cloudwatch(target).put_metric_alarm(
            AlarmName=spec.name,
            AlarmDescription=spec.description,
            Namespace=spec.namespace,
            MetricName=spec.metric,
            Dimensions=[{"Name": k, "Value": v} for k, v in spec.dimensions.items()],
            ComparisonOperator=_COMPARISONS[spec.comparison],
            Threshold=spec.threshold,
            Period=spec.period,
            EvaluationPeriods=spec.evaluation_periods,
            DatapointsToAlarm=spec.datapoints_to_alarm,
            TreatMissingData=_MISSING[spec.when_missing],
            # Applied on creation only; AWS ignores tags when updating. They never change anyway.
            Tags=[{"Key": k, "Value": v} for k, v in self.tags_for(target, spec).items()],
            **{"ExtendedStatistic" if percentile else "Statistic": spec.statistic},
        )

    def delete(self, target: Target, names: Sequence[str]) -> None:
        for start in range(0, len(names), _DELETE_LIMIT):
            batch = list(names[start : start + _DELETE_LIMIT])
            self._cloudwatch(target).delete_alarms(AlarmNames=batch)

    def _cloudwatch(self, target: Target) -> Any:
        return self._clients.get("cloudwatch", target)

    def _tags(self, target: Target, arns: Sequence[str]) -> dict[str, dict[str, str]]:
        found: dict[str, dict[str, str]] = {}
        if len(arns) > _READ_TAGS_DIRECTLY:
            search = self._clients.get("resourcegroupstaggingapi", target)
            pages = search.get_paginator("get_resources").paginate(
                TagFilters=[{"Key": OWNED, "Values": ["true"]}],
                ResourceTypeFilters=["cloudwatch:alarm"],
            )
            found = {
                item["ResourceARN"]: _as_dict(item["Tags"])
                for page in pages
                for item in page["ResourceTagMappingList"]
            }
        # The search can lag behind new alarms, so its silence proves nothing. Ask each directly.
        for arn in arns:
            if arn not in found:
                reply = self._cloudwatch(target).list_tags_for_resource(ResourceARN=arn)
                found[arn] = _as_dict(reply["Tags"])
        return found


def _as_dict(tags: Iterable[Mapping[str, str]]) -> dict[str, str]:
    return {t["Key"]: t["Value"] for t in tags}


def _read(alarm: Mapping[str, Any], tags: Mapping[str, str]) -> ExistingAlarm:
    """Translate an alarm back. Anything we would never write reads as a difference."""
    spec = AlarmSpec(
        name=alarm["AlarmName"],
        resource=ResourceKey(tags.get(KIND, ""), tags.get(NAME, "")),
        metric=alarm.get("MetricName", ""),
        namespace=alarm.get("Namespace", ""),
        dimensions={d["Name"]: d["Value"] for d in alarm.get("Dimensions", ())},
        statistic=alarm.get("ExtendedStatistic") or alarm.get("Statistic", ""),
        comparison=_FROM_COMPARISON.get(alarm["ComparisonOperator"], ""),
        threshold=alarm.get("Threshold", float("nan")),
        period=alarm.get("Period", 0),
        evaluation_periods=alarm["EvaluationPeriods"],
        datapoints_to_alarm=alarm.get("DatapointsToAlarm", alarm["EvaluationPeriods"]),
        when_missing=_FROM_MISSING.get(alarm.get("TreatMissingData", "missing"), ""),
        severity=Severity.WARNING if tags.get(SEVERITY) == "warning" else Severity.CRITICAL,
        description=alarm.get("AlarmDescription", ""),
    )
    # A unit we did not set can stop the alarm from seeing any data.
    if "Unit" in alarm:
        spec = AlarmSpec(**{**vars(spec), "comparison": ""})
    return ExistingAlarm(spec=spec, tags=tags, owned=tags.get(OWNED) == "true")
