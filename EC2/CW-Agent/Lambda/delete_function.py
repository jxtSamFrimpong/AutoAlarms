import json
import logging
import boto3

# --- Centralized Logging Configuration ---
# Create a logger and set the logging level
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# --- Lambda Handler ---
def lambda_handler(event, context):
    """
    Lambda function to delete CloudWatch alarms associated with a terminated EC2 instance.
    This function is triggered by an EventBridge rule for EC2 instance termination events.
    """
    instance_ids_to_delete = []

    try:
        # Check for the expected EventBridge event format
        if 'detail' in event and 'instance-id' in event['detail']:
            instance_ids_to_delete.append(event['detail']['instance-id'])
            logger.info(f"Received termination event for instance ID: {instance_ids_to_delete[0]}")
        # Handle the CloudTrail API call event format
        elif 'requestParameters' in event and 'instancesSet' in event['requestParameters']:
            instances_set = event['requestParameters']['instancesSet']['items']
            for item in instances_set:
                instance_ids_to_delete.append(item['instanceId'])
            logger.info(f"Received termination API call event for instance IDs: {instance_ids_to_delete}")
        else:
            logger.error("Event payload does not contain a supported instance ID format.")
            return {
                'statusCode': 400,
                'body': json.dumps('Unsupported event payload format.')
            }

        # Process each instance ID found in the event
        for instance_id in instance_ids_to_delete:
            delete_alarms_for_instance(instance_id)

    except Exception as e:
        logger.error(f"Failed to process event or delete alarms: {e}", exc_info=True)
        # Re-raise the exception to indicate a failure
        raise e

    return {
        'statusCode': 200,
        'body': json.dumps(f'Successfully processed termination event for instances: {instance_ids_to_delete}')
    }

def delete_alarms_for_instance(instance_id):
    """
    Finds and deletes CloudWatch alarms for a single instance.
    """
    try:
        cloudwatch_client = boto3.client('cloudwatch')
        
        # List to hold the names of alarms found for the instance
        alarms_to_delete = []

        logger.info(f"Searching for alarms across all namespaces for instance ID: {instance_id}")
        
        # Use a paginator to handle cases with a large number of alarms.
        # We no longer filter by Namespace or NamePrefix to ensure we find all alarms.
        paginator = cloudwatch_client.get_paginator('describe_alarms')
        response_iterator = paginator.paginate(
            AlarmTypes=['MetricAlarm'],
            MaxRecords=100
        )

        # Iterate through the pages of the response and check each alarm's dimensions
        for page in response_iterator:
            for alarm in page.get('MetricAlarms', []):
                # Manually check the dimensions to ensure the alarm belongs to the instance
                dimensions = alarm.get('Dimensions', [])
                is_instance_alarm = any(dim.get('Name') == 'InstanceId' and dim.get('Value') == instance_id for dim in dimensions)
                
                if is_instance_alarm:
                    alarms_to_delete.append(alarm['AlarmName'])
                    logger.info(f"Found alarm to delete: {alarm['AlarmName']}")

        if not alarms_to_delete:
            logger.info(f"No alarms found for instance {instance_id}. Nothing to delete.")
            return

        logger.info(f"Found {len(alarms_to_delete)} alarms to delete for {instance_id}: {alarms_to_delete}")
        
        # Delete the alarms in a single batch
        cloudwatch_client.delete_alarms(
            AlarmNames=alarms_to_delete
        )
        
        logger.info(f"Successfully deleted all alarms for instance {instance_id}.")

    except Exception as e:
        logger.error(f"Failed to delete alarms for instance {instance_id}: {e}", exc_info=True)
        # Re-raise the exception to indicate a failure
        raise e