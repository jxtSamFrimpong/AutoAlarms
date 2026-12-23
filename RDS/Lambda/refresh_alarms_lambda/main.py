"""
RDS CloudWatch Alarms Refresh Lambda.
Periodically refreshes alarms to ensure they match current resource specifications.
"""
import os
import sys
import json

# Add shared module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'shared'))

from logger_config import setup_logger
from boto3_singleton import Boto3ClientSingleton
from throttling_manager import ThrottlingManager, retry_with_backoff
from rds_resource_info import RDSResourceInfo

# Setup logging
logger = setup_logger(__name__)


class RDSAlarmRefresher:
    """Refreshes CloudWatch alarms for all RDS resources."""

    def __init__(self, creation_lambda_name: str, region_name: str = None):
        """
        Initialize RDS alarm refresher.

        Args:
            creation_lambda_name: Name of the creation Lambda to invoke
            region_name: AWS region name
        """
        self.creation_lambda_name = creation_lambda_name
        self.region_name = region_name

        # Initialize clients
        self.lambda_client = Boto3ClientSingleton.get_client('lambda', region_name)
        self.cloudwatch_client = Boto3ClientSingleton.get_client('cloudwatch', region_name)
        self.rds_info = RDSResourceInfo(region_name)
        self.throttle_manager = ThrottlingManager(min_delay=0.5, max_delay=2.0)

        logger.info(f"RDSAlarmRefresher initialized with Lambda: {creation_lambda_name}")

    def invoke_creation_lambda(self, resource_type: str, identifier: str) -> dict:
        """
        Invoke the creation Lambda to refresh alarms for a resource.

        Args:
            resource_type: 'instance' or 'cluster'
            identifier: Resource identifier

        Returns:
            Response from creation Lambda
        """
        try:
            self.throttle_manager.wait()

            payload = {
                'source': 'rds.alarm.refresh',
                'detail': {
                    'resource_type': resource_type,
                    'identifier': identifier
                }
            }

            response = self.lambda_client.invoke(
                FunctionName=self.creation_lambda_name,
                InvocationType='RequestResponse',  # Synchronous
                Payload=json.dumps(payload)
            )

            # Parse response
            response_payload = json.loads(response['Payload'].read())

            if response['StatusCode'] == 200:
                logger.info(f"✅ Refreshed alarms for {resource_type}: {identifier}")
                return {
                    'success': True,
                    'resource': identifier,
                    'response': response_payload
                }
            else:
                logger.error(f"❌ Failed to refresh alarms for {resource_type}: {identifier}")
                return {
                    'success': False,
                    'resource': identifier,
                    'error': response_payload
                }

        except Exception as e:
            logger.error(f"Error invoking creation Lambda for {resource_type} {identifier}: {e}")
            return {
                'success': False,
                'resource': identifier,
                'error': str(e)
            }

    def refresh_all_instances(self) -> dict:
        """
        Refresh alarms for all RDS instances.

        Returns:
            Summary of refresh operation
        """
        logger.info("🔄 Refreshing alarms for all RDS instances")

        try:
            # List all instances
            instance_identifiers = self.rds_info.list_all_db_instances()

            if not instance_identifiers:
                logger.info("No RDS instances found")
                return {
                    'instances_processed': 0,
                    'instances_successful': 0,
                    'instances_failed': 0,
                    'results': []
                }

            logger.info(f"Found {len(instance_identifiers)} RDS instances to refresh")

            # Refresh each instance
            results = []
            successful = 0
            failed = 0

            for identifier in instance_identifiers:
                logger.info(f"Refreshing instance: {identifier}")

                result = self.invoke_creation_lambda('instance', identifier)
                results.append(result)

                if result['success']:
                    successful += 1
                else:
                    failed += 1

            logger.info(f"✅ Refreshed {successful}/{len(instance_identifiers)} instances")

            return {
                'instances_processed': len(instance_identifiers),
                'instances_successful': successful,
                'instances_failed': failed,
                'results': results
            }

        except Exception as e:
            logger.error(f"Error refreshing all instances: {e}", exc_info=True)
            return {
                'instances_processed': 0,
                'instances_successful': 0,
                'instances_failed': 0,
                'error': str(e)
            }

    def refresh_all_clusters(self) -> dict:
        """
        Refresh alarms for all RDS clusters.

        Returns:
            Summary of refresh operation
        """
        logger.info("🔄 Refreshing alarms for all RDS clusters")

        try:
            # List all clusters
            cluster_identifiers = self.rds_info.list_all_db_clusters()

            if not cluster_identifiers:
                logger.info("No RDS clusters found")
                return {
                    'clusters_processed': 0,
                    'clusters_successful': 0,
                    'clusters_failed': 0,
                    'results': []
                }

            logger.info(f"Found {len(cluster_identifiers)} RDS clusters to refresh")

            # Refresh each cluster
            results = []
            successful = 0
            failed = 0

            for identifier in cluster_identifiers:
                logger.info(f"Refreshing cluster: {identifier}")

                result = self.invoke_creation_lambda('cluster', identifier)
                results.append(result)

                if result['success']:
                    successful += 1
                else:
                    failed += 1

            logger.info(f"✅ Refreshed {successful}/{len(cluster_identifiers)} clusters")

            return {
                'clusters_processed': len(cluster_identifiers),
                'clusters_successful': successful,
                'clusters_failed': failed,
                'results': results
            }

        except Exception as e:
            logger.error(f"Error refreshing all clusters: {e}", exc_info=True)
            return {
                'clusters_processed': 0,
                'clusters_successful': 0,
                'clusters_failed': 0,
                'error': str(e)
            }

    def cleanup_orphaned_alarms(self) -> dict:
        """
        Find and delete alarms for RDS resources that no longer exist.

        Scans all alarms tagged with MaintainedBy=AutoAlarms, extracts the
        resource identifier from dimensions, checks if the resource still
        exists via the RDS API, and deletes alarms for missing resources.

        Returns:
            Summary of cleanup operation
        """
        logger.info("🧹 Cleaning up orphaned alarms for deleted RDS resources")

        try:
            # Collect all existing RDS instance and cluster identifiers
            existing_instances = set(self.rds_info.list_all_db_instances())
            existing_clusters = set(self.rds_info.list_all_db_clusters())
            existing_resources = existing_instances | existing_clusters

            logger.info(
                f"Found {len(existing_instances)} instances, "
                f"{len(existing_clusters)} clusters in account"
            )

            # Find all AutoAlarms-managed alarms
            orphaned_alarms = []
            total_autoalarms = 0
            paginator = self.cloudwatch_client.get_paginator('describe_alarms')

            for page in paginator.paginate(AlarmTypes=['MetricAlarm']):
                self.throttle_manager.wait()

                for alarm in page.get('MetricAlarms', []):
                    # Check if this alarm is managed by AutoAlarms
                    tags = {t['Key']: t['Value'] for t in alarm.get('Tags', [])}
                    if tags.get('MaintainedBy') != 'AutoAlarms':
                        continue

                    total_autoalarms += 1

                    # Extract resource identifier from dimensions
                    resource_id = None
                    for dim in alarm.get('Dimensions', []):
                        if dim['Name'] in ('DBInstanceIdentifier', 'DBClusterIdentifier'):
                            resource_id = dim['Value']
                            break

                    if resource_id and resource_id not in existing_resources:
                        orphaned_alarms.append(alarm['AlarmName'])
                        logger.debug(f"Orphaned alarm: {alarm['AlarmName']} (resource {resource_id} not found)")

            if not orphaned_alarms:
                logger.info(f"No orphaned alarms found (scanned {total_autoalarms} AutoAlarms)")
                return {
                    'total_autoalarms_scanned': total_autoalarms,
                    'orphaned_alarms_deleted': 0,
                    'orphaned_alarms_failed': 0,
                    'message': f'No orphaned alarms found (scanned {total_autoalarms})'
                }

            logger.info(f"Found {len(orphaned_alarms)} orphaned alarms to delete")

            # Delete orphaned alarms in batches of 100
            deleted = 0
            failed = 0
            batch_size = 100

            for i in range(0, len(orphaned_alarms), batch_size):
                batch = orphaned_alarms[i:i + batch_size]
                try:
                    self.throttle_manager.wait()
                    self.cloudwatch_client.delete_alarms(AlarmNames=batch)
                    deleted += len(batch)
                    logger.info(f"Deleted orphaned alarm batch: {len(batch)} alarms")
                except Exception as e:
                    logger.error(f"Failed to delete orphaned alarm batch: {e}")
                    failed += len(batch)

            logger.info(
                f"✅ Orphaned alarm cleanup complete: {deleted} deleted, "
                f"{failed} failed out of {len(orphaned_alarms)} orphaned"
            )

            return {
                'total_autoalarms_scanned': total_autoalarms,
                'orphaned_alarms_deleted': deleted,
                'orphaned_alarms_failed': failed,
                'message': f'Deleted {deleted} orphaned alarms, {failed} failed'
            }

        except Exception as e:
            logger.error(f"Error during orphaned alarm cleanup: {e}", exc_info=True)
            return {
                'total_autoalarms_scanned': 0,
                'orphaned_alarms_deleted': 0,
                'orphaned_alarms_failed': 0,
                'error': str(e)
            }

    def refresh_all_resources(self) -> dict:
        """
        Refresh alarms for all RDS resources (instances and clusters),
        then clean up orphaned alarms for deleted resources.

        Returns:
            Combined summary of refresh operation
        """
        logger.info("🔄 Starting full refresh of all RDS alarms")

        # Refresh instances
        instance_results = self.refresh_all_instances()

        # Refresh clusters
        cluster_results = self.refresh_all_clusters()

        # Clean up orphaned alarms
        cleanup_results = self.cleanup_orphaned_alarms()

        # Combine results
        total_processed = (
            instance_results.get('instances_processed', 0) +
            cluster_results.get('clusters_processed', 0)
        )
        total_successful = (
            instance_results.get('instances_successful', 0) +
            cluster_results.get('clusters_successful', 0)
        )
        total_failed = (
            instance_results.get('instances_failed', 0) +
            cluster_results.get('clusters_failed', 0)
        )

        logger.info(
            f"✅ Full refresh completed: {total_successful}/{total_processed} resources successful, "
            f"{total_failed} failed, "
            f"{cleanup_results.get('orphaned_alarms_deleted', 0)} orphaned alarms cleaned"
        )

        return {
            'total_processed': total_processed,
            'total_successful': total_successful,
            'total_failed': total_failed,
            'instances': instance_results,
            'clusters': cluster_results,
            'cleanup': cleanup_results,
            'message': f'Refreshed {total_successful} of {total_processed} RDS resources, '
                       f'cleaned {cleanup_results.get("orphaned_alarms_deleted", 0)} orphaned alarms'
        }


def lambda_handler(event, context):
    """
    Lambda handler for RDS alarm refresh.

    Event sources:
    - EventBridge (Scheduled): Periodic refresh
    - Direct invocation: {'refresh_type': 'all|instances|clusters'}

    Args:
        event: Lambda event
        context: Lambda context

    Returns:
        Response dictionary
    """
    logger.info("🚀 RDS Alarm Refresh Lambda started")
    logger.info(f"Event: {json.dumps(event, default=str)}")

    try:
        # Load configuration from environment variables
        creation_lambda_name = os.environ.get('CREATION_LAMBDA_NAME')
        region_name = os.environ.get('AWS_REGION')

        if not creation_lambda_name:
            error_msg = "CREATION_LAMBDA_NAME environment variable not set"
            logger.error(error_msg)
            return {
                'statusCode': 500,
                'body': json.dumps({'error': error_msg})
            }

        # Initialize refresher
        refresher = RDSAlarmRefresher(
            creation_lambda_name=creation_lambda_name,
            region_name=region_name
        )

        # Determine refresh type
        refresh_type = event.get('refresh_type', 'all')

        # Check for EventBridge scheduled event
        if event.get('source') == 'aws.events' and event.get('detail-type') == 'Scheduled Event':
            refresh_type = 'all'
            logger.info("Scheduled event detected, refreshing all resources")

        # Perform refresh based on type
        if refresh_type == 'instances':
            result = refresher.refresh_all_instances()

        elif refresh_type == 'clusters':
            result = refresher.refresh_all_clusters()

        elif refresh_type == 'cleanup':
            result = refresher.cleanup_orphaned_alarms()

        elif refresh_type == 'all':
            result = refresher.refresh_all_resources()

        else:
            error_msg = f"Invalid refresh_type: {refresh_type}. Must be 'all', 'instances', 'clusters', or 'cleanup'"
            logger.error(error_msg)
            return {
                'statusCode': 400,
                'body': json.dumps({'error': error_msg})
            }

        logger.info(f"✅ Lambda execution completed: {result.get('message', 'Refresh completed')}")

        return {
            'statusCode': 200,
            'body': json.dumps(result)
        }

    except Exception as e:
        logger.error(f"❌ Lambda execution failed: {e}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Internal server error'
            })
        }
