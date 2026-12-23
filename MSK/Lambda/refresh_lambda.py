# refresh_lambda.py
import os
import json
import logging
import time
from typing import List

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

class MSKAlarmRefresher:
    """
    Handles the refreshing of alarms for all MSK clusters in the account.
    """
    def __init__(self):
        self.msk_client = boto3.client('kafka')
        self.lambda_client = boto3.client('lambda')
        self.creation_lambda_name = os.environ.get('CREATION_LAMBDA_NAME')

        if not self.creation_lambda_name:
            raise ValueError("Environment variable 'CREATION_LAMBDA_NAME' is not set.")

    @retry_with_backoff()
    def _list_active_clusters(self) -> List[str]:
        """
        Lists the names of all active MSK clusters in the account.
        """
        cluster_names = []
        paginator = self.msk_client.get_paginator('list_clusters')
        pages = paginator.paginate()

        for page in pages:
            for cluster in page['ClusterInfoList']:
                # Only process active clusters
                logger.info('retried cluster: %s', cluster)
                if cluster['State'] == 'ACTIVE':
                    cluster_names.append(cluster['ClusterName'])
        
        return cluster_names

    @retry_with_backoff()
    def _invoke_creation_lambda(self, cluster_name: str):
        """
        Invokes the creation Lambda function for a specific cluster.
        """
        payload = {
            "requestParameters": {
                "clusterName": cluster_name
            }
        }
        
        self.lambda_client.invoke(
            FunctionName=self.creation_lambda_name,
            InvocationType='Event',  # Asynchronous invocation
            Payload=json.dumps(payload)
        )
        logger.info(f"Successfully invoked creation lambda for cluster: {cluster_name}")

    def refresh_all_alarms(self):
        """
        Main method to list clusters and trigger the creation lambda for each.
        """
        logger.info("Starting weekly refresh of MSK alarms...")
        cluster_names = self._list_active_clusters()
        
        if not cluster_names:
            logger.info("No active MSK clusters found to refresh.")
            return {
                'statusCode': 200,
                'body': "No active MSK clusters found."
            }

        for i, cluster_name in enumerate(cluster_names):
            self._invoke_creation_lambda(cluster_name)
            # Add delay between cluster invocations to avoid overwhelming CloudWatch API
            if i < len(cluster_names) - 1:  # Don't sleep after the last cluster
                logger.info(f"Waiting 10 seconds before processing next cluster...")
                time.sleep(10)
        
        logger.info(f"Completed refresh process. Invoked creation lambda for {len(cluster_names)} clusters.")
        
        return {
            'statusCode': 200,
            'body': json.dumps(f"Successfully triggered alarm creation for {len(cluster_names)} clusters.")
        }

def lambda_handler(event, context):
    """
    Main Lambda handler for the refresh function.
    """
    logger.info("Received event: %s", json.dumps(event))
    try:
        refresher = MSKAlarmRefresher()
        return refresher.refresh_all_alarms()
    except Exception as e:
        logger.error(f"Failed to refresh alarms: {e}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps(f"Error refreshing alarms: {e}")
        }
