import json
import logging
import boto3

# --- Centralized Logging Configuration ---
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# --- Lambda Handler ---
def lambda_handler(event, context):
    """
    Lambda function to process messages from a dead letter queue SNS topic.
    It scrapes the payload and re-invokes the original target Lambda function.
    """
    try:
        lambda_client = boto3.client('lambda')

        # SNS events can contain multiple records, so we iterate through them.
        for record in event['Records']:
            # The SNS message is a stringified JSON object
            sns_message = record['Sns']['Message']
            
            # Parse the original payload
            dlq_payload = json.loads(sns_message)

            original_payload = dlq_payload['original_payload']
            target_function = dlq_payload['target_function']
            
            logger.info(f"Processing DLQ message for target function: {target_function}")

            # Re-invoke the target function with the original payload
            lambda_client.invoke(
                FunctionName=target_function,
                InvocationType='Event',
                Payload=json.dumps(original_payload)
            )
            
            logger.info(f"Successfully re-invoked '{target_function}' with payload: {original_payload}")

    except Exception as e:
        logger.error(f"Failed to process SNS message from DLQ: {e}", exc_info=True)
        raise e
    
    return {
        'statusCode': 200,
        'body': json.dumps('Dead letter queue processed successfully.')
    }
