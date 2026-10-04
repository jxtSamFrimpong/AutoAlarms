import json
from config import logger, DASHBOARD_NAME, REGION
from instances import list_all_db_instances, get_instance_configurations
from dashboard import build_dashboard, create_empty_dashboard, update_dashboard


def lambda_handler(event, context):
    """
    Lambda entry point. Rebuilds the CloudWatch dashboard from scratch.

    Event triggers:
    - CloudTrail: CreateDBInstance, DeleteDBInstance, ModifyDBInstance
    - EventBridge scheduled rule: Hourly safety net
    """
    logger.info(f"RDS dashboard updater invoked. Event: {json.dumps(event)}")

    try:
        # List all RDS instances
        instance_ids = list_all_db_instances()
        logger.info(f"Discovered {len(instance_ids)} RDS instances")

        if not instance_ids:
            logger.warning("No instances found. Creating empty dashboard.")
            dashboard_body = create_empty_dashboard()
        else:
            # Get detailed configuration for each instance
            instance_configs = get_instance_configurations(instance_ids)
            logger.info(f"Retrieved configuration for {len(instance_configs)} instances")

            if not instance_configs:
                logger.warning("No valid instance configs. Creating empty dashboard.")
                dashboard_body = create_empty_dashboard()
            else:
                logger.info(f"Building dashboard with {len(instance_configs)} instances")
                dashboard_body = build_dashboard(instance_configs)

        # Upload to CloudWatch
        update_dashboard(dashboard_body)

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'RDS dashboard updated successfully',
                'dashboard_name': DASHBOARD_NAME,
                'instance_count': len(instance_ids) if instance_ids else 0,
                'region': REGION
            })
        }

    except Exception as e:
        logger.error(f"Fatal error updating dashboard: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Dashboard update failed'
            })
        }
