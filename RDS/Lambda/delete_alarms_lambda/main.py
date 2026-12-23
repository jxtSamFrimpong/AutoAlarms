"""
RDS CloudWatch Alarms Deletion Lambda.
Automatically deletes CloudWatch alarms when RDS resources are deleted.
"""
import os
import sys
import json

# Add shared module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'shared'))

from logger_config import setup_logger
from boto3_singleton import Boto3ClientSingleton
from throttling_manager import retry_with_backoff, ThrottlingManager

# Setup logging
logger = setup_logger(__name__)


class RDSAlarmDeleter:
    """Deletes CloudWatch alarms for RDS instances and clusters."""

    def __init__(self, account_name: str = None, region_name: str = None):
        """
        Initialize RDS alarm deleter.

        Args:
            account_name: Account name for alarm naming (optional)
            region_name: AWS region name
        """
        self.account_name = account_name
        self.region_name = region_name

        # Initialize clients
        self.cloudwatch_client = Boto3ClientSingleton.get_client('cloudwatch', region_name)
        self.throttle_manager = ThrottlingManager(min_delay=0.5, max_delay=2.0)

        logger.info(f"RDSAlarmDeleter initialized for account: {account_name or 'N/A'}")

    @retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
    def find_alarms_for_resource(self, resource_identifier: str, resource_type: str) -> list:
        """
        Find all CloudWatch alarms for a specific RDS resource.

        Args:
            resource_identifier: RDS instance or cluster identifier
            resource_type: 'instance' or 'cluster'

        Returns:
            List of alarm names
        """
        try:
            alarm_names = []
            dimension_name = 'DBInstanceIdentifier' if resource_type == 'instance' else 'DBClusterIdentifier'

            # Describe alarms with pagination
            paginator = self.cloudwatch_client.get_paginator('describe_alarms')

            for page in paginator.paginate(AlarmTypes=['MetricAlarm']):
                self.throttle_manager.wait()

                for alarm in page.get('MetricAlarms', []):
                    # Check if alarm is for this resource
                    dimensions = alarm.get('Dimensions', [])

                    for dimension in dimensions:
                        if (dimension['Name'] == dimension_name and
                            dimension['Value'] == resource_identifier):
                            alarm_names.append(alarm['AlarmName'])
                            logger.debug(f"Found alarm: {alarm['AlarmName']}")
                            break

            logger.info(f"Found {len(alarm_names)} alarms for {resource_type} {resource_identifier}")
            return alarm_names

        except Exception as e:
            logger.error(f"Error finding alarms for {resource_identifier}: {e}")
            return []

    @retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
    def delete_alarms(self, alarm_names: list) -> tuple:
        """
        Delete CloudWatch alarms in batches.

        Args:
            alarm_names: List of alarm names to delete

        Returns:
            Tuple of (successful_count, failed_count)
        """
        if not alarm_names:
            logger.info("No alarms to delete")
            return 0, 0

        successful = 0
        failed = 0

        # CloudWatch delete_alarms supports up to 100 alarms per call
        batch_size = 100

        for i in range(0, len(alarm_names), batch_size):
            batch = alarm_names[i:i + batch_size]

            try:
                self.throttle_manager.wait()
                self.cloudwatch_client.delete_alarms(AlarmNames=batch)
                successful += len(batch)
                logger.info(f"✅ Deleted {len(batch)} alarms")

            except Exception as e:
                logger.error(f"❌ Failed to delete alarm batch: {e}")
                failed += len(batch)

        return successful, failed

    def delete_alarms_for_instance(self, db_instance_identifier: str) -> dict:
        """
        Delete all alarms for an RDS instance.

        Args:
            db_instance_identifier: RDS instance identifier

        Returns:
            Dictionary with status and details
        """
        logger.info(f"🗑️ Deleting alarms for DB instance: {db_instance_identifier}")

        try:
            # Find alarms
            alarm_names = self.find_alarms_for_resource(db_instance_identifier, 'instance')

            if not alarm_names:
                logger.info(f"No alarms found for instance: {db_instance_identifier}")
                return {
                    'statusCode': 200,
                    'resource': db_instance_identifier,
                    'resource_type': 'instance',
                    'success': True,
                    'alarms_deleted': 0,
                    'message': f'No alarms found for instance {db_instance_identifier}'
                }

            # Delete alarms
            successful, failed = self.delete_alarms(alarm_names)

            logger.info(f"✅ Deleted {successful}/{len(alarm_names)} alarms for {db_instance_identifier}")

            return {
                'statusCode': 200 if failed == 0 else 207,
                'resource': db_instance_identifier,
                'resource_type': 'instance',
                'success': True,
                'alarms_deleted': successful,
                'alarms_failed': failed,
                'total_alarms': len(alarm_names),
                'message': f'Deleted {successful} alarms for instance {db_instance_identifier}'
            }

        except Exception as e:
            logger.error(f"Error deleting alarms for instance {db_instance_identifier}: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'resource': db_instance_identifier,
                'resource_type': 'instance',
                'success': False,
                'message': f'Error: {str(e)}'
            }

    def delete_alarms_for_cluster(self, db_cluster_identifier: str, member_identifiers: list = None) -> dict:
        """
        Delete all alarms for an RDS cluster and its instances.

        Args:
            db_cluster_identifier: RDS cluster identifier
            member_identifiers: Optional list of member instance identifiers

        Returns:
            Dictionary with status and details
        """
        logger.info(f"🗑️ Deleting alarms for DB cluster: {db_cluster_identifier}")

        try:
            # Find and delete cluster-level alarms
            cluster_alarm_names = self.find_alarms_for_resource(db_cluster_identifier, 'cluster')
            cluster_successful, cluster_failed = self.delete_alarms(cluster_alarm_names)

            # If member identifiers provided, delete their alarms too
            instance_successful = 0
            instance_failed = 0
            instance_results = []

            if member_identifiers:
                for member_id in member_identifiers:
                    logger.info(f"Deleting alarms for cluster member: {member_id}")

                    member_alarm_names = self.find_alarms_for_resource(member_id, 'instance')
                    m_success, m_fail = self.delete_alarms(member_alarm_names)

                    instance_successful += m_success
                    instance_failed += m_fail

                    instance_results.append({
                        'instance': member_id,
                        'alarms_deleted': m_success,
                        'alarms_failed': m_fail
                    })

            total_successful = cluster_successful + instance_successful
            total_failed = cluster_failed + instance_failed
            total_alarms = len(cluster_alarm_names) + sum(len(self.find_alarms_for_resource(m, 'instance'))
                                                           for m in (member_identifiers or []))

            logger.info(
                f"✅ Deleted {total_successful} total alarms for cluster {db_cluster_identifier} "
                f"({cluster_successful} cluster-level, {instance_successful} instance-level)"
            )

            return {
                'statusCode': 200 if total_failed == 0 else 207,
                'resource': db_cluster_identifier,
                'resource_type': 'cluster',
                'success': True,
                'cluster_alarms_deleted': cluster_successful,
                'cluster_alarms_failed': cluster_failed,
                'instance_alarms_deleted': instance_successful,
                'instance_alarms_failed': instance_failed,
                'total_alarms_deleted': total_successful,
                'total_alarms_failed': total_failed,
                'total_alarms': total_alarms,
                'cluster_members': instance_results,
                'message': f'Deleted {total_successful} alarms for cluster {db_cluster_identifier}'
            }

        except Exception as e:
            logger.error(f"Error deleting alarms for cluster {db_cluster_identifier}: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'resource': db_cluster_identifier,
                'resource_type': 'cluster',
                'success': False,
                'message': f'Error: {str(e)}'
            }

    def delete_alarms_by_pattern(self, resource_identifier: str) -> dict:
        """
        Delete alarms by searching for resource identifier in alarm names.
        Fallback method when resource may already be deleted.

        Args:
            resource_identifier: RDS resource identifier

        Returns:
            Dictionary with status and details
        """
        logger.info(f"🔍 Searching for alarms containing: {resource_identifier}")

        try:
            alarm_names = []
            paginator = self.cloudwatch_client.get_paginator('describe_alarms')

            for page in paginator.paginate(AlarmTypes=['MetricAlarm']):
                self.throttle_manager.wait()

                for alarm in page.get('MetricAlarms', []):
                    alarm_name = alarm['AlarmName']

                    # Check if resource identifier is in alarm name
                    if resource_identifier in alarm_name:
                        alarm_names.append(alarm_name)
                        logger.debug(f"Found alarm by pattern: {alarm_name}")

            if not alarm_names:
                logger.info(f"No alarms found matching pattern: {resource_identifier}")
                return {
                    'statusCode': 200,
                    'resource': resource_identifier,
                    'success': True,
                    'alarms_deleted': 0,
                    'message': f'No alarms found matching pattern {resource_identifier}'
                }

            # Delete alarms
            successful, failed = self.delete_alarms(alarm_names)

            logger.info(f"✅ Deleted {successful}/{len(alarm_names)} alarms matching {resource_identifier}")

            return {
                'statusCode': 200 if failed == 0 else 207,
                'resource': resource_identifier,
                'success': True,
                'alarms_deleted': successful,
                'alarms_failed': failed,
                'total_alarms': len(alarm_names),
                'message': f'Deleted {successful} alarms matching pattern {resource_identifier}'
            }

        except Exception as e:
            logger.error(f"Error deleting alarms by pattern {resource_identifier}: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'resource': resource_identifier,
                'success': False,
                'message': f'Error: {str(e)}'
            }


def lambda_handler(event, context):
    """
    Lambda handler for RDS alarm deletion.

    Event sources:
    - EventBridge (CloudTrail): RDS DeleteDBInstance, DeleteDBCluster events
    - Direct invocation: {'resource_type': 'instance|cluster', 'identifier': 'name', 'members': []}

    Args:
        event: Lambda event
        context: Lambda context

    Returns:
        Response dictionary
    """
    logger.info("🚀 RDS Alarm Deletion Lambda started")
    logger.info(f"Event: {json.dumps(event, default=str)}")

    try:
        # Load configuration from environment variables
        account_name = os.environ.get('ACCOUNT_NAME', '')
        region_name = os.environ.get('AWS_REGION')

        # Map account ID to name if ACCOUNT_ID_MAPPING is provided
        account_id_mapping = json.loads(os.environ.get('ACCOUNT_ID_MAPPING', '{}'))
        if account_id_mapping and context:
            account_id = context.invoked_function_arn.split(':')[4]
            account_name = account_id_mapping.get(account_id, account_name)

        # Initialize deleter
        deleter = RDSAlarmDeleter(
            account_name=account_name,
            region_name=region_name
        )

        # Parse event to determine resource type and identifier
        resource_type = None
        resource_identifier = None
        member_identifiers = None

        # Check for direct invocation format
        if 'resource_type' in event and 'identifier' in event:
            resource_type = event['resource_type']
            resource_identifier = event['identifier']
            member_identifiers = event.get('members')
            logger.info(f"Direct invocation: {resource_type} - {resource_identifier}")

        # Check for EventBridge CloudTrail event
        elif event.get('detail-type') == 'AWS API Call via CloudTrail':
            detail = event['detail']
            event_name = detail.get('eventName')
            request_params = detail.get('requestParameters', {})

            if event_name == 'DeleteDBInstance':
                resource_type = 'instance'
                resource_identifier = request_params.get('dBInstanceIdentifier')

            elif event_name == 'DeleteDBCluster':
                resource_type = 'cluster'
                resource_identifier = request_params.get('dBClusterIdentifier')
                # Note: member identifiers won't be in request params for deletion
                # We'll need to use pattern matching

            logger.info(f"CloudTrail event: {event_name} - {resource_identifier}")

        # Validate inputs
        if not resource_identifier:
            error_msg = "Missing required parameter: identifier"
            logger.error(error_msg)
            return {
                'statusCode': 400,
                'body': json.dumps({'error': error_msg, 'event': event})
            }

        # Delete alarms based on resource type
        if resource_type == 'instance':
            result = deleter.delete_alarms_for_instance(resource_identifier)

        elif resource_type == 'cluster':
            result = deleter.delete_alarms_for_cluster(resource_identifier, member_identifiers)

        else:
            # Fallback: try pattern matching
            logger.info(f"Unknown resource type, using pattern matching for: {resource_identifier}")
            result = deleter.delete_alarms_by_pattern(resource_identifier)

        logger.info(f"✅ Lambda execution completed: {result['message']}")

        return {
            'statusCode': result['statusCode'],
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
