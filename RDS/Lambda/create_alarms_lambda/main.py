"""
RDS CloudWatch Alarms Creation Lambda.
Automatically creates CloudWatch alarms when RDS resources are created.
"""
import os
import sys
import json

# Add shared module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'shared'))

from logger_config import setup_logger
from boto3_singleton import Boto3ClientSingleton
from throttling_manager import retry_with_backoff, ThrottlingManager
from rds_resource_info import RDSResourceInfo
from alarm_builder import RDSAlarmBuilder

# Setup logging
logger = setup_logger(__name__)


class RDSAlarmCreator:
    """Creates CloudWatch alarms for RDS instances and clusters."""

    def __init__(
        self,
        account_name: str,
        alarm_actions: list,
        ok_actions: list,
        custom_metrics: dict = None,
        region_name: str = None
    ):
        """
        Initialize RDS alarm creator.

        Args:
            account_name: Account name for alarm naming
            alarm_actions: List of SNS topic ARNs for alarm actions
            ok_actions: List of SNS topic ARNs for OK actions
            custom_metrics: Optional custom metric configurations
            region_name: AWS region name
        """
        self.account_name = account_name
        self.alarm_actions = alarm_actions
        self.ok_actions = ok_actions
        self.custom_metrics = custom_metrics or {}
        self.region_name = region_name

        # Initialize clients
        self.cloudwatch_client = Boto3ClientSingleton.get_client('cloudwatch', region_name)
        self.rds_info = RDSResourceInfo(region_name)
        self.alarm_builder = RDSAlarmBuilder(account_name, alarm_actions, ok_actions)
        self.throttle_manager = ThrottlingManager(min_delay=0.5, max_delay=2.0)

        logger.info(f"RDSAlarmCreator initialized for account: {account_name}")

    @retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
    def create_alarm(self, alarm_config: dict) -> bool:
        """
        Create a single CloudWatch alarm.

        Args:
            alarm_config: CloudWatch alarm configuration

        Returns:
            True if successful, False otherwise
        """
        try:
            self.throttle_manager.wait()
            self.cloudwatch_client.put_metric_alarm(**alarm_config)
            logger.info(f"✅ Created alarm: {alarm_config['AlarmName']}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to create alarm {alarm_config['AlarmName']}: {e}")
            return False

    def create_alarms_for_instance(self, db_instance_identifier: str) -> dict:
        """
        Create all applicable alarms for an RDS instance.

        Args:
            db_instance_identifier: RDS instance identifier

        Returns:
            Dictionary with status and details
        """
        logger.info(f"🔨 Creating alarms for DB instance: {db_instance_identifier}")

        try:
            # Get instance information
            instance_info = self.rds_info.get_db_instance_info(db_instance_identifier)

            if not instance_info:
                logger.error(f"Could not retrieve instance info for: {db_instance_identifier}")
                return {
                    'statusCode': 404,
                    'resource': db_instance_identifier,
                    'resource_type': 'instance',
                    'success': False,
                    'message': f'Instance not found: {db_instance_identifier}'
                }

            # Check if instance is part of a cluster
            if instance_info.get('is_cluster_member'):
                logger.info(f"Instance {db_instance_identifier} is part of cluster "
                           f"{instance_info['cluster_identifier']}. Skipping instance-level alarms.")
                return {
                    'statusCode': 200,
                    'resource': db_instance_identifier,
                    'resource_type': 'instance',
                    'success': True,
                    'message': 'Instance is part of cluster, alarms created at cluster level',
                    'alarms_created': 0
                }

            # Build alarm configurations
            alarm_configs = self.alarm_builder.build_all_instance_alarms(
                db_instance_identifier=db_instance_identifier,
                engine=instance_info['engine'],
                resource_info=instance_info,
                custom_metrics=self.custom_metrics
            )

            logger.info(f"Built {len(alarm_configs)} alarm configurations for {db_instance_identifier}")

            # Create alarms
            successful = 0
            failed = 0

            for alarm_config in alarm_configs:
                if self.create_alarm(alarm_config):
                    successful += 1
                else:
                    failed += 1

            logger.info(f"✅ Created {successful}/{len(alarm_configs)} alarms for {db_instance_identifier}")

            return {
                'statusCode': 200 if failed == 0 else 207,  # 207 = Multi-Status
                'resource': db_instance_identifier,
                'resource_type': 'instance',
                'engine': instance_info['engine'],
                'success': True,
                'alarms_created': successful,
                'alarms_failed': failed,
                'message': f'Created {successful} alarms for instance {db_instance_identifier}'
            }

        except Exception as e:
            logger.error(f"Error creating alarms for instance {db_instance_identifier}: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'resource': db_instance_identifier,
                'resource_type': 'instance',
                'success': False,
                'message': f'Error: {str(e)}'
            }

    def create_alarms_for_cluster(self, db_cluster_identifier: str) -> dict:
        """
        Create all applicable alarms for an RDS cluster and its instances.

        Args:
            db_cluster_identifier: RDS cluster identifier

        Returns:
            Dictionary with status and details
        """
        logger.info(f"🔨 Creating alarms for DB cluster: {db_cluster_identifier}")

        try:
            # Get cluster information
            cluster_info = self.rds_info.get_db_cluster_info(db_cluster_identifier)

            if not cluster_info:
                logger.error(f"Could not retrieve cluster info for: {db_cluster_identifier}")
                return {
                    'statusCode': 404,
                    'resource': db_cluster_identifier,
                    'resource_type': 'cluster',
                    'success': False,
                    'message': f'Cluster not found: {db_cluster_identifier}'
                }

            # Build cluster-level alarm configurations
            cluster_alarm_configs = self.alarm_builder.build_all_cluster_alarms(
                db_cluster_identifier=db_cluster_identifier,
                engine=cluster_info['engine'],
                resource_info=cluster_info,
                custom_metrics=self.custom_metrics
            )

            logger.info(f"Built {len(cluster_alarm_configs)} cluster-level alarm configurations")

            # Create cluster-level alarms
            cluster_successful = 0
            cluster_failed = 0

            for alarm_config in cluster_alarm_configs:
                if self.create_alarm(alarm_config):
                    cluster_successful += 1
                else:
                    cluster_failed += 1

            # Create alarms for each cluster member instance
            instance_results = []
            instance_successful = 0
            instance_failed = 0

            for member_identifier in cluster_info.get('cluster_members', []):
                logger.info(f"Creating alarms for cluster member: {member_identifier}")

                # Get instance info
                instance_info = self.rds_info.get_db_instance_info(member_identifier)

                if not instance_info:
                    logger.warning(f"Could not get info for cluster member: {member_identifier}")
                    instance_failed += 1
                    continue

                # Build instance alarms
                instance_alarm_configs = self.alarm_builder.build_all_instance_alarms(
                    db_instance_identifier=member_identifier,
                    engine=instance_info['engine'],
                    resource_info=instance_info,
                    custom_metrics=self.custom_metrics
                )

                # Create instance alarms
                for alarm_config in instance_alarm_configs:
                    if self.create_alarm(alarm_config):
                        instance_successful += 1
                    else:
                        instance_failed += 1

                instance_results.append({
                    'instance': member_identifier,
                    'alarms_created': len(instance_alarm_configs)
                })

            total_successful = cluster_successful + instance_successful
            total_failed = cluster_failed + instance_failed

            logger.info(
                f"✅ Created {total_successful} total alarms for cluster {db_cluster_identifier} "
                f"({cluster_successful} cluster-level, {instance_successful} instance-level)"
            )

            return {
                'statusCode': 200 if total_failed == 0 else 207,
                'resource': db_cluster_identifier,
                'resource_type': 'cluster',
                'engine': cluster_info['engine'],
                'success': True,
                'cluster_alarms_created': cluster_successful,
                'cluster_alarms_failed': cluster_failed,
                'instance_alarms_created': instance_successful,
                'instance_alarms_failed': instance_failed,
                'total_alarms_created': total_successful,
                'total_alarms_failed': total_failed,
                'cluster_members': instance_results,
                'message': f'Created {total_successful} alarms for cluster {db_cluster_identifier}'
            }

        except Exception as e:
            logger.error(f"Error creating alarms for cluster {db_cluster_identifier}: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'resource': db_cluster_identifier,
                'resource_type': 'cluster',
                'success': False,
                'message': f'Error: {str(e)}'
            }


def lambda_handler(event, context):
    """
    Lambda handler for RDS alarm creation.

    Event sources:
    - EventBridge (CloudTrail): RDS CreateDBInstance, CreateDBCluster events
    - Direct invocation: {'resource_type': 'instance|cluster', 'identifier': 'name'}

    Args:
        event: Lambda event
        context: Lambda context

    Returns:
        Response dictionary
    """
    logger.info("🚀 RDS Alarm Creation Lambda started")
    logger.info(f"Event: {json.dumps(event, default=str)}")

    try:
        # Load configuration from environment variables
        account_name = os.environ.get('ACCOUNT_NAME', '')
        alarm_actions = os.environ.get('ALARM_ACTIONS', '').split(',') if os.environ.get('ALARM_ACTIONS') else []
        ok_actions = os.environ.get('OK_ACTIONS', '').split(',') if os.environ.get('OK_ACTIONS') else []
        custom_metrics = json.loads(os.environ.get('CUSTOM_METRICS', '{}'))
        region_name = os.environ.get('AWS_REGION')

        # Map account ID to name if ACCOUNT_ID_MAPPING is provided
        account_id_mapping = json.loads(os.environ.get('ACCOUNT_ID_MAPPING', '{}'))
        if account_id_mapping and context:
            account_id = context.invoked_function_arn.split(':')[4]
            account_name = account_id_mapping.get(account_id, account_name)

        # Initialize creator
        creator = RDSAlarmCreator(
            account_name=account_name,
            alarm_actions=alarm_actions,
            ok_actions=ok_actions,
            custom_metrics=custom_metrics,
            region_name=region_name
        )

        # Parse event to determine resource type and identifier
        resource_type = None
        resource_identifier = None

        # Check for direct invocation format
        if 'resource_type' in event and 'identifier' in event:
            resource_type = event['resource_type']
            resource_identifier = event['identifier']
            logger.info(f"Direct invocation: {resource_type} - {resource_identifier}")

        # Check for EventBridge CloudTrail event
        elif event.get('detail-type') == 'AWS API Call via CloudTrail':
            detail = event['detail']
            event_name = detail.get('eventName')
            request_params = detail.get('requestParameters', {})

            if event_name == 'CreateDBInstance':
                resource_type = 'instance'
                resource_identifier = request_params.get('dBInstanceIdentifier')

            elif event_name == 'CreateDBCluster':
                resource_type = 'cluster'
                resource_identifier = request_params.get('dBClusterIdentifier')

            logger.info(f"CloudTrail event: {event_name} - {resource_identifier}")

        # Check for refresh invocation
        elif event.get('source') == 'rds.alarm.refresh' and event.get('detail'):
            resource_type = event['detail'].get('resource_type')
            resource_identifier = event['detail'].get('identifier')
            logger.info(f"Refresh invocation: {resource_type} - {resource_identifier}")

        # Validate inputs
        if not resource_type or not resource_identifier:
            error_msg = "Missing required parameters: resource_type and identifier"
            logger.error(error_msg)
            return {
                'statusCode': 400,
                'body': json.dumps({'error': error_msg, 'event': event})
            }

        # Create alarms based on resource type
        if resource_type == 'instance':
            result = creator.create_alarms_for_instance(resource_identifier)
        elif resource_type == 'cluster':
            result = creator.create_alarms_for_cluster(resource_identifier)
        else:
            error_msg = f"Invalid resource_type: {resource_type}. Must be 'instance' or 'cluster'"
            logger.error(error_msg)
            return {
                'statusCode': 400,
                'body': json.dumps({'error': error_msg})
            }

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
