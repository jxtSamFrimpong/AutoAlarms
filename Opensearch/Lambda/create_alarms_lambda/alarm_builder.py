import json

class AlarmBuilder:
    """
    A class to build CloudWatch alarm payloads based on OpenSearch metric configurations.
    """
    def __init__(self, domain_name, account_name, account_id, alarm_actions):
        """
        Initializes the builder with common alarm parameters.

        Args:
            domain_name (str): The name of the OpenSearch domain.
            account_name (str): The name of the AWS account (e.g., 'Dev').
            account_id (str): The AWS account ID (used as ClientId dimension).
            alarm_actions (list): A list of SNS topic ARNs or Lambda function ARNs to be notified.
        """
        self.domain_name = domain_name
        self.account_name = account_name
        self.account_id = account_id
        self.alarm_actions = alarm_actions
        
        # A mapping from the variable name in Terraform to the actual CloudWatch metric name.
        self.metric_name_mapping = {
            'ThroughputThrottle': 'ThroughputThrottle',
            'IopsThrottle': 'IopsThrottle',
            'MasterCPUUtilization': 'MasterCPUUtilization',
            'CPUUtilization': 'CPUUtilization',
            'ClusterStatusRed': 'ClusterStatus.red',
            'WriteLatency': 'WriteLatency',
            'ReadLatency': 'ReadLatency',
            'FreeStorageSpace': 'FreeStorageSpace',
            'JVMMemoryPressure': 'JVMMemoryPressure',
            'ThreadpoolWriteQueue': 'ThreadpoolWriteQueue',
            'ClusterStatusYellow': 'ClusterStatus.yellow',
            'OldGenJVMMemoryPressure': 'OldGenJVMMemoryPressure',
            'MasterOldGenJVMMemoryPressure': 'MasterOldGenJVMMemoryPressure',
            'ThreadpoolSearchRejected': 'ThreadpoolSearchRejected',
            'ThreadpoolWriteRejected': 'ThreadpoolWriteRejected',
            'MinimumFreeStorageSpace': 'FreeStorageSpace',
            'ThreadpoolSearchQueue': 'ThreadpoolSearchQueue'
        }

    def _build_standard_alarm(self, metric_key, config):
        """
        Builds a standard metric alarm payload.
        """
        metric_name = self.metric_name_mapping.get(metric_key)
        if not metric_name:
            raise ValueError(f"Unknown metric key: {metric_key}")

        # Construct the alarm name using a clear format
        alarm_name = f"{self.account_name}: aws/es {self.domain_name} {metric_name} >= {config['threshold']}"

        # The key fix is using 'Stat' instead of 'Statistic' for the Boto3 API
        # The variables.tf file uses 'statistic' as a variable name.
        # We map that to the correct API parameter 'Stat'
        payload = {
            'AlarmName': alarm_name,
            'AlarmDescription': f"Alarm for {self.domain_name} {metric_name}",
            'ComparisonOperator': 'GreaterThanOrEqualToThreshold',
            'EvaluationPeriods': config['evaluation_periods'],
            'DatapointsToAlarm': config['datapoints_to_alarm'],
            'ActionsEnabled': True,
            'AlarmActions': self.alarm_actions,
            'OKActions': self.alarm_actions,
            'Threshold': config['threshold'],
            'TreatMissingData': config['treat_missing_data'],
            'Metrics': [
                {
                    'Id': 'm1',
                    'MetricStat': {
                        'Metric': {
                            'Namespace': 'AWS/ES',
                            'MetricName': metric_name,
                            'Dimensions': [
                                {'Name': 'DomainName', 'Value': self.domain_name},
                                {'Name': 'ClientId', 'Value': self.account_id},
                            ]
                        },
                        'Period': config['period'],
                        'Stat': config['statistic'],  # Corrected parameter name
                    },
                    'ReturnData': True,
                },
            ]
        }
        return payload

    def _build_minimum_freespace_alarm(self, config):
        """
        Builds the MinimumFreeStorageSpace alarm using a metric query.
        """
        metric_name = self.metric_name_mapping.get('MinimumFreeStorageSpace')
        alarm_name = f"{self.account_name}: aws/es {self.domain_name} {metric_name} < 25%"

        payload = {
            'AlarmName': alarm_name,
            'AlarmDescription': f"Alarm for {self.domain_name} Minimum Free Storage Space",
            'ComparisonOperator': 'LessThanThreshold', # Note: different comparison operator
            'EvaluationPeriods': config['evaluation_periods'],
            'DatapointsToAlarm': config['datapoints_to_alarm'],
            'ActionsEnabled': True,
            'AlarmActions': self.alarm_actions,
            'OKActions': self.alarm_actions,
            'Threshold': config['threshold'],
            'TreatMissingData': config['treat_missing_data'],
            'Metrics': [
                {
                    'Id': 'm1',
                    'MetricStat': {
                        'Metric': {
                            'Namespace': 'AWS/ES',
                            'MetricName': metric_name,
                            'Dimensions': [
                                {'Name': 'DomainName', 'Value': self.domain_name},
                                {'Name': 'ClientId', 'Value': self.account_id},
                            ]
                        },
                        'Period': config['period'],
                        'Stat': config['statistic'], # Still using 'Stat'
                    },
                    'ReturnData': False,
                },
                {
                    'Id': 'e1',
                    'Expression': 'FLOOR(m1/1024)', # This is the metric query expression
                    'Label': 'MinimumFreeStorageSpace',
                    'ReturnData': True,
                },
            ]
        }
        return payload

    def _build_free_space_alarm(self, metric_key, config):
        """
        Builds a standard metric alarm payload.
        """
        metric_name = self.metric_name_mapping.get(metric_key)
        if not metric_name:
            raise ValueError(f"Unknown metric key: {metric_key}")

        # Construct the alarm name using a clear format
        alarm_name = f"{self.account_name}: aws/es {self.domain_name} {metric_name} < 25%"

        # The key fix is using 'Stat' instead of 'Statistic' for the Boto3 API
        # The variables.tf file uses 'statistic' as a variable name.
        # We map that to the correct API parameter 'Stat'
        payload = {
            'AlarmName': alarm_name,
            'AlarmDescription': f"Alarm for {self.domain_name} {metric_name}",
            'ComparisonOperator': 'LessThanThreshold',
            'EvaluationPeriods': config['evaluation_periods'],
            'DatapointsToAlarm': config['datapoints_to_alarm'],
            'ActionsEnabled': True,
            'AlarmActions': self.alarm_actions,
            'OKActions': self.alarm_actions,
            'Threshold': config['threshold'],
            'TreatMissingData': config['treat_missing_data'],
            'Metrics': [
                {
                    'Id': 'm1',
                    'MetricStat': {
                        'Metric': {
                            'Namespace': 'AWS/ES',
                            'MetricName': metric_name,
                            'Dimensions': [
                                {'Name': 'DomainName', 'Value': self.domain_name},
                                {'Name': 'ClientId', 'Value': self.account_id},
                            ]
                        },
                        'Period': config['period'],
                        'Stat': config['statistic'],  # Corrected parameter name
                    },
                    'ReturnData': True,
                },
            ]
        }
        return payload

    def _build_threadpool_rejected_alarm(self, metric_key, config):
        """
        Builds a rate-based alarm for monotonically increasing rejection counters.

        ThreadpoolSearchRejected and ThreadpoolWriteRejected are cumulative counters
        that never decrement unless nodes are replaced. Alerting on an absolute value
        causes permanent ALARM state even after the root cause is resolved.

        Instead, RATE(METRICS()) computes rejections/second. A rate of 0 means the
        counter stopped growing — the alarm auto-recovers without requiring a node restart.
        """
        metric_name = self.metric_name_mapping.get(metric_key)
        if not metric_name:
            raise ValueError(f"Unknown metric key: {metric_key}")

        alarm_name = f"{self.account_name}: aws/es {self.domain_name} {metric_name} rate > 0"

        payload = {
            'AlarmName': alarm_name,
            'AlarmDescription': (
                f"Fires when {metric_name} is actively increasing for domain {self.domain_name}. "
                f"Rate-based — auto-recovers when rejections stop growing."
            ),
            'ComparisonOperator': 'GreaterThanThreshold',
            'EvaluationPeriods': config['evaluation_periods'],
            'DatapointsToAlarm': config['datapoints_to_alarm'],
            'ActionsEnabled': True,
            'AlarmActions': self.alarm_actions,
            'OKActions': self.alarm_actions,
            'Threshold': 0,
            'TreatMissingData': config['treat_missing_data'],
            'Metrics': [
                {
                    'Id': 'm1',
                    'MetricStat': {
                        'Metric': {
                            'Namespace': 'AWS/ES',
                            'MetricName': metric_name,
                            'Dimensions': [
                                {'Name': 'DomainName', 'Value': self.domain_name},
                                {'Name': 'ClientId',   'Value': self.account_id},
                            ]
                        },
                        'Period': config['period'],
                        'Stat': 'Maximum',
                    },
                    'ReturnData': False,
                },
                {
                    'Id': 'e1',
                    'Expression': 'RATE(m1)',
                    'Label': f'{metric_name}Rate',
                    'Period': config['period'],
                    'ReturnData': True,
                },
            ]
        }
        return payload

    def get_alarm_payload(self, metric_key, config):
        """
        Factory method to get the correct alarm payload based on the metric key.
        """
        if metric_key == 'MinimumFreeStorageSpace':
            return self._build_minimum_freespace_alarm(config)
        elif metric_key == 'FreeStorageSpace':
            return self._build_free_space_alarm(metric_key, config)
        elif metric_key in ('ThreadpoolSearchRejected', 'ThreadpoolWriteRejected'):
            return self._build_threadpool_rejected_alarm(metric_key, config)
        else:
            return self._build_standard_alarm(metric_key, config)

