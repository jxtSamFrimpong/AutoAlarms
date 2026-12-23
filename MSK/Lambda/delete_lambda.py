# delete_lambda.py
import os
import json
import logging
from typing import List, Dict, Any

import boto3
from botocore.exceptions import ClientError
from utils import retry_with_backoff, send_to_teams

# --- Setup Logging and Clients ---
logger = logging.getLogger(__name__)

# Assumes the utils.py file is available in the Lambda deployment package
# It provides the retry_with_backoff decorator and the send_to_teams function.
# from utils import retry_with_backoff, send_to_teams
# NOTE: The above import is a placeholder. In a real-world scenario, you would bundle `utils.py`
# with this file in your Lambda deployment package.

class MSKAlarmDeleter:
    """
    Handles the deletion of CloudWatch alarms for a single MSK cluster.
    """
    def __init__(self, cluster_name: str):
        self.cluster_name = cluster_name
        self.cloudwatch_client = boto3.client('cloudwatch')

    def _is_msk_alarm_for_cluster(self, alarm: Dict[str, Any]) -> bool:
        """
        Checks if an alarm is an MSK alarm for the specified cluster by examining metric dimensions.
        Returns True if the alarm has AWS/Kafka namespace and matching cluster name.
        """
        # Check standard metric alarms (KafkaDataLogsDiskUsed, HeapMemoryAfterGC)
        if 'Namespace' in alarm and alarm['Namespace'] == 'AWS/Kafka':
            if 'Dimensions' in alarm:
                cluster_name_found = False
                broker_id_found = False
                
                for dimension in alarm['Dimensions']:
                    if dimension.get('Name') == 'Cluster Name' and dimension.get('Value') == self.cluster_name:
                        cluster_name_found = True
                    elif dimension.get('Name') == 'Broker ID':
                        broker_id_found = True
                
                if cluster_name_found and broker_id_found:
                    logger.info(f"Found standard MSK alarm: {alarm['AlarmName']} for cluster {self.cluster_name}")
                    return True

        # Check metric math/expression-based alarms (CPU calculated metric)
        if 'Metrics' in alarm:
            for metric_query in alarm['Metrics']:
                if ('MetricStat' in metric_query and 
                    'Metric' in metric_query['MetricStat'] and
                    'Namespace' in metric_query['MetricStat']['Metric'] and
                    metric_query['MetricStat']['Metric']['Namespace'] == 'AWS/Kafka'):
                    
                    dimensions = metric_query['MetricStat']['Metric'].get('Dimensions', [])
                    cluster_name_found = False
                    broker_id_found = False
                    
                    for dimension in dimensions:
                        if dimension.get('Name') == 'Cluster Name' and dimension.get('Value') == self.cluster_name:
                            cluster_name_found = True
                        elif dimension.get('Name') == 'Broker ID':
                            broker_id_found = True
                    
                    if cluster_name_found and broker_id_found:
                        logger.info(f"Found expression-based MSK alarm: {alarm['AlarmName']} for cluster {self.cluster_name}")
                        return True
        
        return False

    @retry_with_backoff()
    def _find_alarms_to_delete(self) -> List[Dict[str, Any]]:
        """
        Finds all CloudWatch alarms associated with the MSK cluster by checking metric dimensions.
        Searches specifically for AWS/Kafka namespace alarms with matching cluster name and broker ID.
        """
        alarms_to_delete = []
        paginator = self.cloudwatch_client.get_paginator('describe_alarms')
        
        logger.info(f"Searching for MSK alarms with AWS/Kafka namespace and cluster name: {self.cluster_name}")
        
        # Search all metric alarms - we'll filter by dimensions
        pages = paginator.paginate(AlarmTypes=['MetricAlarm'])
        total_alarms_checked = 0

        for page in pages:
            for alarm in page['MetricAlarms']:
                total_alarms_checked += 1
                alarm_name = alarm['AlarmName']
                
                # Use dimension-based detection instead of name matching
                if self._is_msk_alarm_for_cluster(alarm):
                    logger.info(f"✓ Will delete MSK alarm: {alarm_name}")
                    alarms_to_delete.append(alarm)
        
        logger.info(f"Checked {total_alarms_checked} total alarms")
        logger.info(f"Found {len(alarms_to_delete)} MSK alarms to delete for cluster '{self.cluster_name}'")
        
        if alarms_to_delete:
            alarm_names = [alarm['AlarmName'] for alarm in alarms_to_delete]
            logger.info(f"Alarms to delete: {', '.join(alarm_names)}")
        
        return alarms_to_delete

    @retry_with_backoff()
    def _delete_alarms_in_batches(self, alarm_names: List[str]):
        """
        Deletes alarms in batches of 100.
        """
        for i in range(0, len(alarm_names), 100):
            batch = alarm_names[i:i + 100]
            self.cloudwatch_client.delete_alarms(AlarmNames=batch)
            logger.info(f"Successfully deleted a batch of {len(batch)} alarms.")

    def delete_alarms_for_cluster(self):
        """
        Main method to find, notify, and delete alarms for a cluster.
        """
        logger.info(f"Starting alarm deletion process for cluster: {self.cluster_name}")
        
        alarms_to_delete = self._find_alarms_to_delete()
        
        if not alarms_to_delete:
            logger.info(f"No alarms found to delete for cluster: {self.cluster_name}")
            # Send a notification that no alarms were found
            message_title = f"No CloudWatch alarms found for MSK cluster **`{self.cluster_name}`** during deletion event."
            send_to_teams(message_title, '', [])
            return {
                'statusCode': 200,
                'body': json.dumps(f"No alarms found for cluster: {self.cluster_name}")
            }

        alarm_names_to_delete = [alarm['AlarmName'] for alarm in alarms_to_delete]
        
        # Take inspiration from your main.py: send a Teams message before deletion
        message_title = f"The following CloudWatch alarms for MSK cluster **`{self.cluster_name}`** are about to be deleted. This action was triggered by a cluster deletion event."
        send_to_teams(message_title, '', alarm_names_to_delete)
        
        self._delete_alarms_in_batches(alarm_names_to_delete)
        
        logger.info(f"Successfully deleted all alarms for cluster: {self.cluster_name}")
        
        return {
            'statusCode': 200,
            'body': json.dumps(f'Successfully deleted alarms for cluster: {self.cluster_name}')
        }

def lambda_handler(event, context):
    """
    Main Lambda handler for the deletion function.
    """
    logger.info("Received event: %s", json.dumps(event))
    try:
        # The EventBridge rule sends a CloudTrail event. We need to parse it.
        cluster_name = event['responseElements']['clusterArn'].split("/")[1]
    except (KeyError, IndexError) as e:
        logger.error(f"Event payload is missing required data: {e}")
        return {
            'statusCode': 400,
            'body': json.dumps("Invalid event payload. Expected 'clusterName' in event details.")
        }
        
    deleter = MSKAlarmDeleter(cluster_name)
    return deleter.delete_alarms_for_cluster()

