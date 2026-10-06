"""
CloudWatch alarm builder for RDS resources.
Constructs alarm configurations with proper naming and parameters.
"""
import os
import logging
from typing import Dict, List, Optional
from rds_metrics_config import get_metrics_for_engine, calculate_dynamic_threshold, get_namespace_for_engine

logger = logging.getLogger(__name__)


class RDSAlarmBuilder:
    """Builds CloudWatch alarm configurations for RDS resources."""

    def __init__(self, account_name: str, alarm_actions: List[str], ok_actions: List[str] = None, tags: List[Dict] = None):
        """
        Initialize RDS alarm builder.

        Args:
            account_name: Account name prefix for alarm names (e.g., "Dev", "Prod")
            alarm_actions: List of SNS topic ARNs for alarm actions
            ok_actions: List of SNS topic ARNs for OK actions
            tags: List of tags to apply to all alarms (will be merged with default tags)
        """
        self.account_name = account_name
        self.alarm_actions = alarm_actions or []
        self.ok_actions = ok_actions or []

        # Default tags for all alarms created by this system
        self.default_tags = [
            {
                'Key': 'MaintainedBy',
                'Value': 'AutoAlarms'
            },
            {
                'Key': 'AutoAlarmsVersion',
                'Value': os.environ.get('MODULE_VERSION', '0.1.6')  # Fallback to 0.1.6 if not set
            }
        ]

        # Merge with user-provided tags
        self.tags = self.default_tags + (tags or [])

    def build_alarm_name(
        self,
        resource_identifier: str,
        metric_name: str,
        threshold: float,
        comparison_operator: str,
        namespace: str = 'AWS/RDS',
        unit: str = None,
        threshold_percentage: float = None,
        use_percentage_in_name: bool = False,
        label: str = None
    ) -> str:
        """
        Build alarm name following the pattern:
        [account_name] [namespace] [resource_name] [metric] [operator] [threshold][unit] [(label)]

        Examples:
          "Prod: aws/rds my-database CPUUtilization >= 80%"
          "Prod: aws/docdb my-docdb-cluster FreeStorageSpace <= 10% (CriticallyLow)"

        Args:
            resource_identifier: RDS instance or cluster identifier
            metric_name: CloudWatch metric name (display name for alarm)
            threshold: Alarm threshold value (actual value sent to CloudWatch)
            comparison_operator: Comparison operator
            namespace: CloudWatch namespace (e.g., 'AWS/RDS', 'AWS/DocDB')
            unit: Unit of measurement (Percent, Milliseconds, etc.)
            threshold_percentage: The percentage value to display in the alarm name (if using percentage)
            use_percentage_in_name: Whether to use percentage in the alarm name instead of actual value
            label: Optional label appended in parentheses e.g. 'CriticallyLow' → '(CriticallyLow)'

        Returns:
            Formatted alarm name
        """
        # Map comparison operators to symbols
        operator_map = {
            'GreaterThanThreshold': '>=',
            'GreaterThanOrEqualToThreshold': '>=',
            'LessThanThreshold': '<=',
            'LessThanOrEqualToThreshold': '<=',
            'LessThanLowerOrGreaterThanUpperThreshold': 'outside',
            'LessThanLowerThreshold': '<',
            'GreaterThanUpperThreshold': '>',
        }

        operator_symbol = operator_map.get(comparison_operator, comparison_operator)

        # Format threshold with unit
        # If use_percentage_in_name is True, always show percentage regardless of actual unit
        if use_percentage_in_name and threshold_percentage is not None:
            threshold_str = f"{threshold_percentage:.0f}%"
        elif unit == 'Percent':
            threshold_str = f"{threshold:.0f}%"
        elif unit == 'Milliseconds':
            threshold_str = f"{threshold:.0f}ms"
        elif unit == 'Seconds':
            threshold_str = f"{threshold:.0f}s"
        elif unit == 'Megabytes':
            threshold_str = f"{threshold:.0f}MB"
        elif unit == 'Gigabytes':
            threshold_str = f"{threshold:.2f}GB"
        elif unit == 'Bytes':
            # Convert to GB for readability
            threshold_gb = threshold / (1024 ** 3)
            threshold_str = f"{threshold_gb:.2f}GB"
        else:
            threshold_str = f"{threshold:.0f}"

        # Build alarm name
        account_prefix = f"{self.account_name}: " if self.account_name else ""
        namespace_display = namespace.lower()
        alarm_name = (
            f"{account_prefix}{namespace_display} {resource_identifier} "
            f"{metric_name} {operator_symbol} {threshold_str}"
        )

        if label:
            alarm_name += f" ({label})"

        return alarm_name

    def build_instance_alarm(
        self,
        db_instance_identifier: str,
        metric_name: str,
        metric_config: Dict,
        resource_info: Dict = None,
        custom_threshold: float = None,
        namespace: str = 'AWS/RDS'
    ) -> Dict:
        """
        Build alarm configuration for an RDS instance.

        Args:
            db_instance_identifier: RDS instance identifier
            metric_name: CloudWatch metric name (config key, may include suffix like _High or _VeryHigh)
            metric_config: Metric configuration from rds_metrics_config
            resource_info: Optional resource information for dynamic thresholds
            custom_threshold: Optional custom threshold to override default

        Returns:
            CloudWatch PutMetricAlarm API parameters
        """
        # Get actual CloudWatch metric name (for multi-tier alarms like CPUUtilization_High)
        actual_metric_name = metric_config.get('metric_name', metric_name)

        # Check if this metric uses percentage-based threshold
        use_percentage_threshold = metric_config.get('use_percentage_threshold', False)
        threshold_percentage = metric_config['threshold']  # This is the percentage value from config

        # Calculate dynamic threshold if resource info is provided
        threshold = custom_threshold
        if threshold is None and resource_info and use_percentage_threshold:
            # For percentage-based metrics, calculate actual value from percentage
            dynamic_threshold = calculate_dynamic_threshold(
                actual_metric_name,
                resource_info,
                threshold_percentage
            )
            threshold = dynamic_threshold if dynamic_threshold is not None else metric_config['threshold']
        elif threshold is None:
            threshold = metric_config['threshold']

        # Build display name for alarm.
        # If the metric config has a label (e.g. FreeStorageSpace_CriticallyLow), use the actual
        # CloudWatch metric name as display so the label appears only at the end of the alarm name:
        #   "Prod aws/rds my-db FreeStorageSpace <= 10% (CriticallyLow)"
        # Otherwise fall back to the config key with underscores replaced by spaces, which is how
        # multi-tier alarms like FreeableMemory_Low render as "FreeableMemory Low".
        label = metric_config.get('label')
        if label:
            display_metric_name = actual_metric_name
        else:
            display_metric_name = metric_name.replace('_', ' ')

        alarm_name = self.build_alarm_name(
            resource_identifier=db_instance_identifier,
            metric_name=display_metric_name,
            threshold=threshold,
            comparison_operator=metric_config['comparison_operator'],
            namespace=namespace,
            unit=metric_config.get('unit'),
            threshold_percentage=threshold_percentage if use_percentage_threshold else None,
            use_percentage_in_name=use_percentage_threshold,
            label=label
        )

        alarm_config = {
            'AlarmName': alarm_name,
            'AlarmDescription': f"{metric_config['description']} for RDS instance {db_instance_identifier}",
            'ActionsEnabled': True,
            'AlarmActions': self.alarm_actions,
            'OKActions': self.ok_actions,
            'MetricName': actual_metric_name,  # Use actual CloudWatch metric name
            'Namespace': namespace,
            'Statistic': metric_config['statistic'],
            'Dimensions': [
                {
                    'Name': 'DBInstanceIdentifier',
                    'Value': db_instance_identifier
                }
            ],
            'Period': metric_config['period'],
            'EvaluationPeriods': metric_config['evaluation_periods'],
            'DatapointsToAlarm': metric_config['datapoints_to_alarm'],
            'Threshold': threshold,
            'ComparisonOperator': metric_config['comparison_operator'],
            'TreatMissingData': metric_config['treat_missing_data'],
            'Tags': self.tags  # Add tags to identify Auto-Alarms managed alarms
        }

        # Don't add unit to alarm config for percentage-based thresholds that use actual values
        # CloudWatch expects the metric's native unit (Bytes, Count, etc.)
        if not use_percentage_threshold and metric_config.get('unit'):
            alarm_config['Unit'] = metric_config['unit']

        return alarm_config

    def build_cluster_alarm(
        self,
        db_cluster_identifier: str,
        metric_name: str,
        metric_config: Dict,
        resource_info: Dict = None,
        custom_threshold: float = None,
        namespace: str = 'AWS/RDS'
    ) -> Dict:
        """
        Build alarm configuration for an RDS cluster.

        Args:
            db_cluster_identifier: RDS cluster identifier
            metric_name: CloudWatch metric name (config key, may include suffix like _High or _VeryHigh)
            metric_config: Metric configuration from rds_metrics_config
            resource_info: Optional resource information for dynamic thresholds
            custom_threshold: Optional custom threshold to override default

        Returns:
            CloudWatch PutMetricAlarm API parameters
        """
        # Get actual CloudWatch metric name (for multi-tier alarms like CPUUtilization_High)
        actual_metric_name = metric_config.get('metric_name', metric_name)

        # Check if this metric uses percentage-based threshold
        use_percentage_threshold = metric_config.get('use_percentage_threshold', False)
        threshold_percentage = metric_config['threshold']  # This is the percentage value from config

        # Calculate dynamic threshold if resource info is provided
        threshold = custom_threshold
        if threshold is None and resource_info and use_percentage_threshold:
            # For percentage-based metrics, calculate actual value from percentage
            dynamic_threshold = calculate_dynamic_threshold(
                actual_metric_name,
                resource_info,
                threshold_percentage
            )
            threshold = dynamic_threshold if dynamic_threshold is not None else metric_config['threshold']
        elif threshold is None:
            threshold = metric_config['threshold']

        # Build display name for alarm — same logic as build_instance_alarm.
        label = metric_config.get('label')
        if label:
            display_metric_name = actual_metric_name
        else:
            display_metric_name = metric_name.replace('_', ' ')

        alarm_name = self.build_alarm_name(
            resource_identifier=db_cluster_identifier,
            metric_name=display_metric_name,
            threshold=threshold,
            comparison_operator=metric_config['comparison_operator'],
            namespace=namespace,
            unit=metric_config.get('unit'),
            threshold_percentage=threshold_percentage if use_percentage_threshold else None,
            use_percentage_in_name=use_percentage_threshold,
            label=label
        )

        alarm_config = {
            'AlarmName': alarm_name,
            'AlarmDescription': f"{metric_config['description']} for RDS cluster {db_cluster_identifier}",
            'ActionsEnabled': True,
            'AlarmActions': self.alarm_actions,
            'OKActions': self.ok_actions,
            'MetricName': actual_metric_name,  # Use actual CloudWatch metric name
            'Namespace': namespace,
            'Statistic': metric_config['statistic'],
            'Dimensions': [
                {
                    'Name': 'DBClusterIdentifier',
                    'Value': db_cluster_identifier
                }
            ],
            'Period': metric_config['period'],
            'EvaluationPeriods': metric_config['evaluation_periods'],
            'DatapointsToAlarm': metric_config['datapoints_to_alarm'],
            'Threshold': threshold,
            'ComparisonOperator': metric_config['comparison_operator'],
            'TreatMissingData': metric_config['treat_missing_data'],
            'Tags': self.tags  # Add tags to identify Auto-Alarms managed alarms
        }

        # Don't add unit to alarm config for percentage-based thresholds that use actual values
        # CloudWatch expects the metric's native unit (Bytes, Count, etc.)
        if not use_percentage_threshold and metric_config.get('unit'):
            alarm_config['Unit'] = metric_config['unit']

        return alarm_config

    def build_all_instance_alarms(
        self,
        db_instance_identifier: str,
        engine: str,
        resource_info: Dict = None,
        custom_metrics: Dict = None
    ) -> List[Dict]:
        """
        Build all applicable alarm configurations for an RDS instance.

        Args:
            db_instance_identifier: RDS instance identifier
            engine: RDS engine type
            resource_info: Optional resource information for dynamic thresholds
            custom_metrics: Optional custom metric configurations to override defaults

        Returns:
            List of CloudWatch PutMetricAlarm API parameters
        """
        metrics_config = get_metrics_for_engine(engine, is_cluster=False)
        namespace = get_namespace_for_engine(engine)

        # Override with custom metrics if provided
        if custom_metrics:
            metrics_config.update(custom_metrics)

        alarms = []

        for metric_name, metric_config in metrics_config.items():
            try:
                # Resolve the actual CloudWatch metric name from the config
                actual_metric_name = metric_config.get('metric_name', metric_name)

                if actual_metric_name == 'DBLoad' and resource_info:
                    if not resource_info.get('performance_insights_enabled', False):
                        logger.info(
                            f"Skipping DBLoad alarm for {db_instance_identifier}: "
                            f"Performance Insights is not enabled on this instance"
                        )
                        continue

                # Skip FreeableMemory_Low alarm for instances with 2 GiB or less memory
                # to avoid noisy alarms on small instances (keep VeryLow for critical alerts)
                if metric_name == 'FreeableMemory_Low' and resource_info:
                    allocated_memory_mb = resource_info.get('allocated_memory_mb', 0)
                    if allocated_memory_mb <= 2048:  # 2 GiB or less (t3.micro = 1 GiB, t3.small = 2 GiB)
                        logger.info(
                            f"Skipping FreeableMemory_Low alarm for {db_instance_identifier}: "
                            f"instance has only {allocated_memory_mb} MiB memory (<= 2 GiB threshold)"
                        )
                        continue

                # Skip metrics gated behind a feature flag env var
                requires_feature_flag = metric_config.get('requires_feature_flag')
                if requires_feature_flag:
                    if os.environ.get(requires_feature_flag, 'false').lower() != 'true':
                        logger.info(
                            f"Skipping {metric_name} alarm for {db_instance_identifier}: "
                            f"{requires_feature_flag} is not enabled"
                        )
                        continue

                # Skip metrics that require logical replication if it is not active
                # Note: We no longer pre-check CloudWatch metric availability via list_metrics()
                # because: (1) it's expensive for 43+ instances, (2) CloudWatch alarms naturally
                # don't trigger if metric is missing, (3) reduces API calls and timeout risk.
                # The metric check was causing false negatives during throttling.
                # To disable OldestReplicationSlotLag alarms, set requires_logical_replication: False
                # in rds_metrics_config.py if needed for specific engines.
                if metric_config.get('requires_logical_replication') and resource_info:
                    # Only skip if explicitly marked as not having replication capability
                    # (e.g., non-PostgreSQL engines or RDS Proxy instances)
                    if 'has_logical_replication' in resource_info and not resource_info['has_logical_replication']:
                        logger.info(
                            f"Skipping {metric_name} alarm for {db_instance_identifier}: "
                            f"resource does not support logical replication"
                        )
                        continue

                alarm_config = self.build_instance_alarm(
                    db_instance_identifier=db_instance_identifier,
                    metric_name=metric_name,
                    metric_config=metric_config,
                    resource_info=resource_info,
                    namespace=namespace
                )
                alarms.append(alarm_config)
                logger.debug(f"Built alarm config for {db_instance_identifier}: {metric_name}")

            except Exception as e:
                logger.error(f"Error building alarm for {db_instance_identifier} - {metric_name}: {e}")

        return alarms

    def build_all_cluster_alarms(
        self,
        db_cluster_identifier: str,
        engine: str,
        resource_info: Dict = None,
        custom_metrics: Dict = None
    ) -> List[Dict]:
        """
        Build all applicable alarm configurations for an RDS cluster.

        Args:
            db_cluster_identifier: RDS cluster identifier
            engine: RDS engine type
            resource_info: Optional resource information for dynamic thresholds
            custom_metrics: Optional custom metric configurations to override defaults

        Returns:
            List of CloudWatch PutMetricAlarm API parameters
        """
        metrics_config = get_metrics_for_engine(engine, is_cluster=True)
        namespace = get_namespace_for_engine(engine)

        # Override with custom metrics if provided
        if custom_metrics:
            metrics_config.update(custom_metrics)

        alarms = []

        for metric_name, metric_config in metrics_config.items():
            try:
                # Resolve the actual CloudWatch metric name from the config
                actual_metric_name = metric_config.get('metric_name', metric_name)

                if actual_metric_name == 'DBLoad' and resource_info:
                    if not resource_info.get('performance_insights_enabled', False):
                        logger.info(
                            f"Skipping DBLoad alarm for {db_cluster_identifier}: "
                            f"Performance Insights is not enabled on this instance"
                        )
                        continue

                # Skip FreeableMemory_Low alarm for clusters with 2 GiB or less memory
                # to avoid noisy alarms on small instances (keep VeryLow for critical alerts)
                if metric_name == 'FreeableMemory_Low' and resource_info:
                    allocated_memory_mb = resource_info.get('allocated_memory_mb', 0)
                    if allocated_memory_mb <= 2048:  # 2 GiB or less (t3.micro = 1 GiB, t3.small = 2 GiB)
                        logger.info(
                            f"Skipping FreeableMemory_Low alarm for {db_cluster_identifier}: "
                            f"cluster has only {allocated_memory_mb} MiB memory (<= 2 GiB threshold)"
                        )
                        continue

                # Skip metrics gated behind a feature flag env var
                requires_feature_flag = metric_config.get('requires_feature_flag')
                if requires_feature_flag:
                    if os.environ.get(requires_feature_flag, 'false').lower() != 'true':
                        logger.info(
                            f"Skipping {metric_name} alarm for {db_cluster_identifier}: "
                            f"{requires_feature_flag} is not enabled"
                        )
                        continue

                # Skip metrics that require logical replication if it is not active
                # Note: We no longer pre-check CloudWatch metric availability via list_metrics()
                # because: (1) it's expensive for 43+ instances, (2) CloudWatch alarms naturally
                # don't trigger if metric is missing, (3) reduces API calls and timeout risk.
                if metric_config.get('requires_logical_replication') and resource_info:
                    if 'has_logical_replication' in resource_info and not resource_info['has_logical_replication']:
                        logger.info(
                            f"Skipping {metric_name} alarm for {db_cluster_identifier}: "
                            f"resource does not support logical replication"
                        )
                        continue

                alarm_config = self.build_cluster_alarm(
                    db_cluster_identifier=db_cluster_identifier,
                    metric_name=metric_name,
                    metric_config=metric_config,
                    resource_info=resource_info,
                    namespace=namespace
                )
                alarms.append(alarm_config)
                logger.debug(f"Built alarm config for {db_cluster_identifier}: {metric_name}")

            except Exception as e:
                logger.error(f"Error building alarm for {db_cluster_identifier} - {metric_name}: {e}")

        return alarms
