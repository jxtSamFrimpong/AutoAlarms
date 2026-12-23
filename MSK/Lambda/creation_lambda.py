# creation_lambda.py
import os
import json
import logging
import time
from typing import Dict, Any

import boto3
from botocore.exceptions import ClientError
from utils import retry_with_backoff

# --- Setup Logging and Clients ---
logger = logging.getLogger(__name__)

# Assumes the utils.py file is available in the Lambda deployment package
# It provides the retry_with_backoff decorator.
# from utils import retry_with_backoff
# NOTE: The above import is a placeholder. In a real-world scenario, you would bundle `utils.py`
# with this file in your Lambda deployment package.

class MSKAlarmCreator:
    """
    Handles the creation of CloudWatch alarms for a single MSK cluster.
    """
    def __init__(self, cluster_name: str):
        self.cluster_name = cluster_name
        self.cloudwatch_client = boto3.client('cloudwatch')
        self.msk_client = boto3.client('kafka')
        self.sts_client = boto3.client('sts')
        
        self.account_id = self._get_account_id()
        self.account_name = self._get_account_name()
        
        # Alarm configuration from environment variables, with defaults
        self.alarm_actions = [a for a in os.environ.get('ALARM_ACTIONS', '').split(',') if a]
        self.ok_actions = [a for a in os.environ.get('OK_ACTIONS', '').split(',') if a]
        self.tags = json.loads(os.environ.get('ALARM_TAGS', '{}'))

        # Default thresholds from your variables.tf
        self.cpu_config = json.loads(os.environ.get('CPU_CONFIG', json.dumps({
            "threshold": 60, "period": 300, "evaluation_periods": 1, "statistic": "Average", "treat_missing_data": "breaching", "datapoints_to_alarm": 1
        })))
        self.disk_config = json.loads(os.environ.get('DISK_CONFIG', json.dumps({
            "threshold": 70, "period": 300, "evaluation_periods": 1, "statistic": "Average", "treat_missing_data": "missing", "datapoints_to_alarm": 1
        })))
        self.memory_config = json.loads(os.environ.get('MEMORY_CONFIG', json.dumps({
            "threshold": 60, "period": 300, "evaluation_periods": 1, "statistic": "Average", "treat_missing_data": "missing", "datapoints_to_alarm": 1
        })))

    def _get_account_id(self) -> str:
        """Get the AWS account ID of the current environment."""
        try:
            return self.sts_client.get_caller_identity()['Account']
        except ClientError:
            logger.error("Could not retrieve AWS account ID.")
            return "unknown-account"

    def _get_account_name(self) -> str:
        """
        Retrieves the friendly account name from environment variables.
        This assumes the mapping is provided as an environment variable.
        Example: `ACCOUNT_ID_MAPPING='{"123456789012": "prod", "987654321098": "dev"}'`
        """
        mapping_str = os.environ.get('ACCOUNT_ID_MAPPING', '{}')
        try:
            mapping = json.loads(mapping_str)
            return mapping.get(self.account_id, "")
        except json.JSONDecodeError:
            logger.error("Failed to parse ACCOUNT_ID_MAPPING environment variable.")
            return ""

    @retry_with_backoff()
    def _get_cluster_broker_ids(self) -> list:
        """
        Retrieves the list of broker IDs for the specified cluster.
        """
        try:
            response = self.msk_client.list_nodes(ClusterArn=self.cluster_arn)
            broker_ids = [int(node['BrokerNodeInfo']['BrokerId']) for node in response['NodeInfoList']]
            return broker_ids
        except ClientError as e:
            if e.response['Error']['Code'] == 'NotFoundException':
                logger.warning(f"Cluster with name {self.cluster_name} not found. It may have been deleted.")
                return []
            else:
                raise e

    @retry_with_backoff()
    def _get_cluster_arn(self):
        """
        Retrieves the ARN for the specified cluster.
        """
        paginator = self.msk_client.get_paginator('list_clusters')
        pages = paginator.paginate()
        for page in pages:
            for cluster in page['ClusterInfoList']:
                if cluster['ClusterName'] == self.cluster_name:
                    return cluster['ClusterArn']
        raise ValueError(f"MSK cluster '{self.cluster_name}' not found.")

    @retry_with_backoff(retries=5, delay=2, backoff=2)
    def _create_alarm(self, alarm_config: Dict[str, Any]):
        """
        A helper function to create a single CloudWatch metric alarm.
        """
        self.cloudwatch_client.put_metric_alarm(**alarm_config)
        logger.info(f"Successfully created alarm: {alarm_config['AlarmName']}")

    def create_alarms_for_cluster(self):
        """
        Main method to orchestrate the alarm creation process.
        """
        try:
            self.cluster_arn = self._get_cluster_arn()
            broker_ids = self._get_cluster_broker_ids()

            if not broker_ids:
                logger.info(f"No active brokers found for cluster {self.cluster_name}. Skipping alarm creation.")
                return { 'statusCode': 200, 'body': f"No brokers found for cluster {self.cluster_name}" }

            for broker_id in broker_ids:
                # Replicate the alarm creation logic from your main.tf
                
                # Alarm for CPUUtilization (calculated metric)
                account_prefix = f"{self.account_name}: " if self.account_name else ""
                cpu_alarm_name = f"{account_prefix}aws/msk {self.cluster_name} {broker_id} CPU_Utilization >= {self.cpu_config['threshold']}%"
                
                cpu_alarm_config = {
                    'AlarmName': cpu_alarm_name,
                    'AlarmDescription': f"High CPU utilization for broker {broker_id} in cluster {self.cluster_name}",
                    'ComparisonOperator': 'GreaterThanOrEqualToThreshold',
                    'EvaluationPeriods': self.cpu_config['evaluation_periods'],
                    'DatapointsToAlarm': self.cpu_config['datapoints_to_alarm'],
                    'Threshold': self.cpu_config['threshold'],
                    'TreatMissingData': self.cpu_config['treat_missing_data'],
                    'ActionsEnabled': True,
                    'AlarmActions': self.alarm_actions,
                    'OKActions': self.ok_actions,
                    'Tags': [
                        {'Key': k, 'Value': v} for k, v in self.tags.items()
                    ],
                    'Metrics': [
                        {
                            'Id': 'm1',
                            'MetricStat': {
                                'Metric': {
                                    'Namespace': 'AWS/Kafka',
                                    'MetricName': 'CpuSystem',
                                    'Dimensions': [
                                        {'Name': 'Broker ID', 'Value': str(broker_id)},
                                        {'Name': 'Cluster Name', 'Value': self.cluster_name},
                                    ]
                                },
                                'Period': self.cpu_config['period'],
                                'Stat': self.cpu_config['statistic'],
                            },
                            'ReturnData': False,
                        },
                        {
                            'Id': 'm2',
                            'MetricStat': {
                                'Metric': {
                                    'Namespace': 'AWS/Kafka',
                                    'MetricName': 'CpuUser',
                                    'Dimensions': [
                                        {'Name': 'Broker ID', 'Value': str(broker_id)},
                                        {'Name': 'Cluster Name', 'Value': self.cluster_name},
                                    ]
                                },
                                'Period': self.cpu_config['period'],
                                'Stat': self.cpu_config['statistic'],
                            },
                            'ReturnData': False,
                        },
                        {
                            'Id': 'e1',
                            'Expression': 'm1+m2', # SUM(METRICS()) from your terraform
                            'Label': 'CPUUtilization',
                            'ReturnData': True,
                        }
                    ]
                }
                self._create_alarm(cpu_alarm_config)
                
                # Add delay between alarm creation calls to avoid throttling
                time.sleep(1)
                
                # Alarm for KafkaDataLogsDiskUsed
                disk_alarm_name = f"{account_prefix}aws/msk {self.cluster_name}-{broker_id} KafkaDataLogsDiskUsed >= {self.disk_config['threshold']}%"
                disk_alarm_config = {
                    'AlarmName': disk_alarm_name,
                    'AlarmDescription': f"High KafkaDataLogsDiskUsed of {self.cluster_name}-{broker_id} msk",
                    'ComparisonOperator': 'GreaterThanOrEqualToThreshold',
                    'EvaluationPeriods': self.disk_config['evaluation_periods'],
                    'DatapointsToAlarm': self.disk_config['datapoints_to_alarm'],
                    'Threshold': self.disk_config['threshold'],
                    'TreatMissingData': self.disk_config['treat_missing_data'],
                    'ActionsEnabled': True,
                    'AlarmActions': self.alarm_actions,
                    'OKActions': self.ok_actions,
                    'Tags': [
                        {'Key': k, 'Value': v} for k, v in self.tags.items()
                    ],
                    'MetricName': 'KafkaDataLogsDiskUsed',
                    'Namespace': 'AWS/Kafka',
                    'Period': self.disk_config['period'],
                    'Statistic': self.disk_config['statistic'],
                    'Dimensions': [
                        {'Name': 'Broker ID', 'Value': str(broker_id)},
                        {'Name': 'Cluster Name', 'Value': self.cluster_name}
                    ]
                }
                self._create_alarm(disk_alarm_config)
                
                # Add delay between alarm creation calls to avoid throttling
                time.sleep(1)

                # Alarm for HeapMemoryAfterGC
                memory_alarm_name = f"{account_prefix}aws/msk {self.cluster_name}-{broker_id} HeapMemoryAfterGC >= {self.memory_config['threshold']}"
                memory_alarm_config = {
                    'AlarmName': memory_alarm_name,
                    'AlarmDescription': f"Low memory of {self.cluster_name}-{broker_id} msk",
                    'ComparisonOperator': 'GreaterThanOrEqualToThreshold',
                    'EvaluationPeriods': self.memory_config['evaluation_periods'],
                    'DatapointsToAlarm': self.memory_config['datapoints_to_alarm'],
                    'Threshold': self.memory_config['threshold'],
                    'TreatMissingData': self.memory_config['treat_missing_data'],
                    'ActionsEnabled': True,
                    'AlarmActions': self.alarm_actions,
                    'OKActions': self.ok_actions,
                    'Tags': [
                        {'Key': k, 'Value': v} for k, v in self.tags.items()
                    ],
                    'MetricName': 'HeapMemoryAfterGC',
                    'Namespace': 'AWS/Kafka',
                    'Period': self.memory_config['period'],
                    'Statistic': self.memory_config['statistic'],
                    'Dimensions': [
                        {'Name': 'Broker ID', 'Value': str(broker_id)},
                        {'Name': 'Cluster Name', 'Value': self.cluster_name}
                    ]
                }
                self._create_alarm(memory_alarm_config)
                
                # Add delay between brokers to avoid throttling
                if broker_id != broker_ids[-1]:  # Don't sleep after the last broker
                    time.sleep(2)

            return {
                'statusCode': 200,
                'body': json.dumps(f"Successfully created alarms for cluster: {self.cluster_name}")
            }
        except Exception as e:
            logger.error(f"Failed to create alarms for cluster {self.cluster_name}: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'body': json.dumps(f"Error creating alarms: {e}")
            }

def lambda_handler(event, context):
    """
    Main Lambda handler for the creation function.
    """
    logger.info("Received event: %s", json.dumps(event))
    try:
        # The EventBridge rule sends a CloudTrail event. We need to parse it.
        cluster_name = event['requestParameters']['clusterName']
    except (KeyError, IndexError) as e:
        logger.error(f"Event payload is missing required data: {e}")
        return {
            'statusCode': 400,
            'body': json.dumps("Invalid event payload. Expected 'clusterName' in event details.")
        }
    
    creator = MSKAlarmCreator(cluster_name)
    return creator.create_alarms_for_cluster()

