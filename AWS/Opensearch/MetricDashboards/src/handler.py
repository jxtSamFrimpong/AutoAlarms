import json
from config import logger, DASHBOARD_NAME, REGION
from domains import list_all_domains, get_domain_configurations
from dashboard import build_dashboard, create_empty_dashboard, update_dashboard


def lambda_handler(event, context):
    """Lambda entry point. Rebuilds the CloudWatch dashboard from scratch."""
    logger.info(f"Dashboard updater invoked. Event: {json.dumps(event)}")

    try:
        domains = list_all_domains()
        logger.info(f"Discovered {len(domains)} OpenSearch domains")

        if not domains:
            logger.warning("No domains found. Creating empty dashboard.")
            dashboard_body = create_empty_dashboard()
        else:
            domain_configs = get_domain_configurations(domains)
            logger.info(f"Retrieved configuration for {len(domain_configs)} domains")

            if not domain_configs:
                logger.warning("No valid domain configs. Creating empty dashboard.")
                dashboard_body = create_empty_dashboard()
            else:
                logger.info("Building dashboard with percentage widgets")
                dashboard_body = build_dashboard(domain_configs)

        update_dashboard(dashboard_body)

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Dashboard updated successfully',
                'dashboard_name': DASHBOARD_NAME,
                'domain_count': len(domains) if domains else 0,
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
