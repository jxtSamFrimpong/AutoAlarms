import os
import json
import logging
import boto3

# Set up logging based on the environment variable
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def lambda_handler(event, context):
    """
    Lambda handler to refresh OpenSearch CloudWatch alarms.
    It retrieves a list of all OpenSearch domains and triggers the alarm
    creation/refresh process for each one.
    """
    logger.info("Received event: %s", json.dumps(event))

    # Parse environment variables
    try:
        alarm_actions = os.environ.get('ALARM_ACTIONS')
        account_id_to_name_mapping = json.loads(os.environ.get('ACCOUNT_ID_TO_NAME_MAPPING', '{}'))
        create_alarms_function_name = os.environ.get('CREATE_ALARMS_FUNCTION_NAME')
        if not create_alarms_function_name:
            raise ValueError("CREATE_ALARMS_FUNCTION_NAME environment variable is not set.")
    except json.JSONDecodeError as e:
        logger.error("Error decoding JSON from environment variables: %s", e)
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to parse environment variables.')
        }
    except ValueError as e:
        logger.error("Configuration error: %s", e)
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to load required configuration.')
        }

    # Initialize the AWS clients
    try:
        opensearch_client = boto3.client('opensearch')
        lambda_client = boto3.client('lambda')
    except Exception as e:
        logger.error("Error initializing AWS clients: %s", e)
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to initialize AWS clients.')
        }

    try:
        # The key fix: call list_domain_names() without any paginators.
        # This API does not support pagination.
        response = opensearch_client.list_domain_names()
        domain_names = [domain['DomainName'] for domain in response['DomainNames']]

        logger.info("Successfully listed OpenSearch domains: %s", domain_names)

        for domain_name in domain_names:
            logger.info("Triggering alarm creation for domain: %s", domain_name)
            
            # Form the payload to pass to the create_alarms_lambda
            payload = {
                "domain_name": domain_name
            }

            # Invoke the create_alarms_lambda function asynchronously
            # Using InvocationType='Event' for asynchronous, non-blocking invocation
            lambda_client.invoke(
                FunctionName=create_alarms_function_name,
                InvocationType='Event',
                Payload=json.dumps(payload)
            )

        logger.info("OpenSearch domain refresh process completed.")
        
        return {
            'statusCode': 200,
            'body': json.dumps('OpenSearch domain alarm refresh completed successfully!')
        }

    except Exception as e:
        logger.error("Error during OpenSearch domain refresh: %s", e)
        # Log a detailed stack trace for debugging
        import traceback
        logger.error(traceback.format_exc())
        return {
            'statusCode': 500,
            'body': json.dumps(f'An error occurred: {e}')
        }
