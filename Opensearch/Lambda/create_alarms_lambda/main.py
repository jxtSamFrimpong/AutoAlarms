import os
import json
import logging
import time
import boto3
from botocore.config import Config
from alarm_builder import AlarmBuilder
from domain_info_fetcher import DomainInfoFetcher

# Set up logging
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load configurations from environment variables
try:
    # Initialize an empty dictionary to hold all alarm configs
    ALARM_CONFIGS = {}

    # Define a list of expected alarm configuration keys
    ALARM_KEYS = [
        "ThroughputThrottle", "IopsThrottle", "MasterCPUUtilization",
        "CPUUtilization", "WriteLatency", "ReadLatency", "JVMMemoryPressure",
        "FreeStorageSpace", "MasterOldGenJVMMemoryPressure", "ThreadpoolSearchRejected",
        "ThreadpoolWriteRejected", "ThreadpoolWriteQueue", "ThreadpoolSearchQueue",
        "ClusterStatusRed", "ClusterStatusYellow", "OldGenJVMMemoryPressure",
        "MinimumFreeStorageSpace"
    ]
    config_str = json.loads(os.environ.get('ALARM_CONFIGS'))

    # Loop through the expected keys and load them from environment variables
    for key in ALARM_KEYS:
        print('iterating for', key)
        if config_str[key]:
            ALARM_CONFIGS[key] = config_str[key]
            logger.info("Successfully loaded configuration for: %s", key)
        else:
            logger.warning("Configuration for '%s' not found in environment variables. Skipping.", key)
            
    alarm_actions_str = os.environ.get('ALARM_ACTIONS')
    if alarm_actions_str:
        ALARM_ACTIONS = alarm_actions_str.split(',')
    else:
        ALARM_ACTIONS = []
        logger.warning("ALARM_ACTIONS environment variable is not set.")

    account_id_to_name_mapping_str = os.environ.get('ACCOUNT_ID_TO_NAME_MAPPING')
    if account_id_to_name_mapping_str:
        ACCOUNT_ID_TO_NAME_MAPPING = json.loads(account_id_to_name_mapping_str)
    else:
        ACCOUNT_ID_TO_NAME_MAPPING = {}
        logger.warning("ACCOUNT_ID_TO_NAME_MAPPING environment variable is not set.")

except json.JSONDecodeError as e:
    logger.error("Error decoding a JSON environment variable: %s", e)
    # Re-raise the error to fail the Lambda invocation if a variable is malformed
    raise e

def lambda_handler(event, context):
    """
    Lambda handler to create CloudWatch alarms for a given OpenSearch domain.
    """
    logger.info("Received event: %s", json.dumps(event))

    try:
        domain_name = event.get('domain_name')
        if not domain_name:
            raise ValueError("Payload is missing 'domain_name'.")

        # Extract account ID from the Lambda context ARN
        account_id = context.invoked_function_arn.split(':')[4]
        account_name = ACCOUNT_ID_TO_NAME_MAPPING.get(account_id, 'unknown')

    except (json.JSONDecodeError, ValueError) as e:
        logger.error("Error during event parsing or configuration loading: %s", e)
        return {
            'statusCode': 400,
            'body': json.dumps('Invalid event payload or environment configuration.')
        }

    try:
        _boto_config = Config(retries={'mode': 'adaptive', 'max_attempts': 10})
        cloudwatch_client = boto3.client('cloudwatch', config=_boto_config)
        opensearch_client = boto3.client('opensearch')

        # Initialize the DomainInfoFetcher to get domain details
        domain_info_fetcher = DomainInfoFetcher()
        storage_info = domain_info_fetcher.get_domain_storage_info(domain_name)
        
        # Check if we successfully retrieved storage info
        if storage_info:
            per_node_storage = storage_info['storage_per_node_gb']
            total_nodes = storage_info['total_nodes']
            total_storage = per_node_storage * total_nodes

            dynamic_min_free_storage_threshold = per_node_storage * 0.25
            dynamic_free_storage_threshold = total_storage * 0.25

            
            logger.info("Setting dynamic threshold for FreeStorageSpace to: %s GB", dynamic_free_storage_threshold)
            
            # Update the configuration dictionary with the new dynamic thresholds
            print('alarm configs', ALARM_CONFIGS)
            ALARM_CONFIGS['MinimumFreeStorageSpace']['threshold'] = dynamic_min_free_storage_threshold
            ALARM_CONFIGS['FreeStorageSpace']['threshold'] = dynamic_free_storage_threshold
        else:
            logger.warning("Could not fetch storage info for domain %s. Alarms will be created with default static thresholds.", domain_name)

        # Initialize the AlarmBuilder with the updated configurations
        alarm_builder = AlarmBuilder(domain_name, account_name, account_id, ALARM_ACTIONS)

        # Loop through all the alarm configurations and create the alarms.
        # The 0.4s sleep spreads calls to ~2.5/sec per invocation, keeping aggregate
        # burst within CloudWatch's PutMetricAlarm limit across parallel domain Lambdas.
        for metric_key, config in ALARM_CONFIGS.items():
            try:
                payload = alarm_builder.get_alarm_payload(metric_key, config)
                cloudwatch_client.put_metric_alarm(**payload)
                logger.info("Successfully created/updated alarm: %s", payload['AlarmName'])
            except Exception as e:
                logger.error("Error creating/updating alarm for metric %s: %s", metric_key, e)
                import traceback
                logger.error(traceback.format_exc())
            finally:
                time.sleep(0.4)
        
        return {
            'statusCode': 200,
            'body': json.dumps(f'Successfully processed alarms for domain: {domain_name}')
        }

    except Exception as e:
        logger.error("Error during alarm creation for domain %s: %s", domain_name, e)
        import traceback
        logger.error(traceback.format_exc())
        return {
            'statusCode': 500,
            'body': json.dumps(f'An error occurred: {e}')
        }
