"""
Instance Monitoring Configuration Module

Determines whether Datadog and CloudWatch alarms should be set up for an EC2 instance
using two independent exclusion filters. All instances receive the CloudWatch agent.

Environment Variables:
    DATADOG_EXCLUSION_TAGS  - JSON dict; matching instances skip Datadog installation
    ALARM_EXCLUSION_TAGS    - JSON dict; matching instances skip CloudWatch alarm creation

Tag filter format:
    {"TagKey": ["value1", "value2"]}   exact value match (case-insensitive)
    {"TagKey": ["*"]}                  match any instance that has this tag key
"""

import json
import logging
import os
from typing import Dict, List, Tuple

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class InstanceMonitoringConfig:
    """
    Monitoring decisions for a single EC2 instance.
    The CloudWatch agent is always installed; Datadog and alarms are conditional.
    """

    def __init__(self, install_datadog: bool, create_alarms: bool):
        self.install_cloudwatch = True
        self.install_datadog = install_datadog
        self.create_alarms = create_alarms

    def __repr__(self) -> str:
        return (
            f"InstanceMonitoringConfig("
            f"install_cloudwatch={self.install_cloudwatch}, "
            f"install_datadog={self.install_datadog}, "
            f"create_alarms={self.create_alarms})"
        )


class MonitoringEligibilityChecker:
    """
    Applies two independent exclusion filters to decide what monitoring an instance receives.

    DATADOG_EXCLUSION_TAGS  → skip Datadog if any filter tag matches
    ALARM_EXCLUSION_TAGS    → skip CloudWatch alarms if any filter tag matches

    All instances still receive the CloudWatch agent regardless of these filters.
    """

    def __init__(self):
        self.datadog_exclusion_tags = self._parse_tags(
            os.environ.get('DATADOG_EXCLUSION_TAGS', '{}')
        )
        self.alarm_exclusion_tags = self._parse_tags(
            os.environ.get('ALARM_EXCLUSION_TAGS', '{}')
        )
        logger.info(
            f"MonitoringEligibilityChecker initialized: "
            f"datadog_exclusion_keys={list(self.datadog_exclusion_tags.keys())}, "
            f"alarm_exclusion_keys={list(self.alarm_exclusion_tags.keys())}"
        )

    def _parse_tags(self, json_string: str) -> Dict[str, List[str]]:
        """
        Parse a JSON tag filter into {tag_key: [lowercase_values]}.
        Use ["*"] as the value list to match any instance that has the tag key.
        """
        if not json_string or json_string.strip() in ('', '{}'):
            return {}
        try:
            parsed = json.loads(json_string)
            if not isinstance(parsed, dict):
                logger.error(f"Tag filter must be a JSON object, got: {type(parsed)}")
                return {}
            result = {}
            for key, values in parsed.items():
                if not isinstance(values, list):
                    logger.warning(f"Tag filter values for '{key}' must be a list, skipping")
                    continue
                result[key] = [str(v).lower() for v in values]
            return result
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse tag filter JSON: {e}")
            return {}

    def _to_dict(self, instance_tags: List[Dict[str, str]]) -> Dict[str, str]:
        return {tag['Key']: tag['Value'] for tag in instance_tags if tag.get('Key')}

    def _is_excluded(
        self,
        tags_dict: Dict[str, str],
        exclusion_filter: Dict[str, List[str]],
    ) -> Tuple[bool, str]:
        """
        Check if the instance matches any entry in the exclusion filter.
        Returns (excluded, matched_tag_description).
        Wildcard ["*"] matches any value for the given tag key.
        Value matching is case-insensitive.
        """
        for filter_key, filter_values in exclusion_filter.items():
            if filter_key not in tags_dict:
                continue
            if '*' in filter_values:
                return True, f"{filter_key}={tags_dict[filter_key]}"
            if str(tags_dict[filter_key]).lower() in filter_values:
                return True, f"{filter_key}={tags_dict[filter_key]}"
        return False, ''

    def check(
        self,
        instance_tags: List[Dict[str, str]],
        instance_id: str = 'unknown',
    ) -> InstanceMonitoringConfig:
        """
        Determine monitoring configuration for an instance.

        Args:
            instance_tags: AWS tag list [{'Key': ..., 'Value': ...}, ...]
            instance_id:   Used for logging only.

        Returns:
            InstanceMonitoringConfig
        """
        tags_dict = self._to_dict(instance_tags)

        dd_excluded, dd_reason = self._is_excluded(tags_dict, self.datadog_exclusion_tags)
        alarm_excluded, alarm_reason = self._is_excluded(tags_dict, self.alarm_exclusion_tags)

        if dd_excluded:
            logger.info(f"Instance {instance_id}: Datadog excluded — matched tag {dd_reason}")
        else:
            logger.info(f"Instance {instance_id}: Datadog will be installed")

        if alarm_excluded:
            logger.info(f"Instance {instance_id}: CloudWatch alarms excluded — matched tag {alarm_reason}")
        else:
            logger.info(f"Instance {instance_id}: CloudWatch alarms will be created")

        return InstanceMonitoringConfig(
            install_datadog=not dd_excluded,
            create_alarms=not alarm_excluded,
        )

    def check_for_instance(
        self,
        instance_id: str,
        ec2_client=None,
    ) -> InstanceMonitoringConfig:
        """
        Fetch instance tags from EC2 and return the monitoring configuration.
        Primarily used in integration tests with a mocked EC2 client.
        """
        if ec2_client is None:
            import boto3
            ec2_client = boto3.client('ec2')

        try:
            response = ec2_client.describe_instances(InstanceIds=[instance_id])
            reservations = response.get('Reservations', [])
            if not reservations or not reservations[0].get('Instances'):
                logger.warning(f"Instance {instance_id} not found; applying default config")
                return InstanceMonitoringConfig(install_datadog=True, create_alarms=True)
            instance_tags = reservations[0]['Instances'][0].get('Tags', [])
            return self.check(instance_tags, instance_id)
        except Exception as e:
            logger.error(f"Failed to fetch tags for {instance_id}: {e}")
            return InstanceMonitoringConfig(install_datadog=True, create_alarms=True)
