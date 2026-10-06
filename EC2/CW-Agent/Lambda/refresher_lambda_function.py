import json
import logging
import boto3
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    """
    Scans all running EC2 instances and invokes the CW agent installer Lambda for each one.
    Triggered by a scheduled EventBridge rule (e.g. weekly) to ensure monitoring is
    consistently applied across the fleet.
    """
    try:
        lambda_client = boto3.client('lambda')
        ec2_client = boto3.client('ec2')

        alarm_creation_lambda_name = os.environ.get('ALARM_CREATION_LAMBDA_NAME', 'alarm_creation_lambda')

        logger.info("Starting EC2 instance scan for monitoring refresh.")

        paginator = ec2_client.get_paginator('describe_instances')
        response_iterator = paginator.paginate(
            Filters=[{'Name': 'instance-state-name', 'Values': ['running']}]
        )

        instance_count = 0

        for page in response_iterator:
            for reservation in page['Reservations']:
                for instance in reservation['Instances']:
                    instance_id = instance['InstanceId']
                    instance_name = next(
                        (tag['Value'] for tag in instance.get('Tags', []) if tag['Key'] == 'Name'),
                        'Unnamed'
                    )
                    instance_count += 1
                    logger.info(f"Scheduling monitoring refresh for: {instance_id} ({instance_name})")

                    lambda_client.invoke(
                        FunctionName=alarm_creation_lambda_name,
                        InvocationType='Event',
                        Payload=json.dumps({"detail": {"instance-id": instance_id}}),
                    )

        logger.info(f"Scan complete. Scheduled {instance_count} instances for monitoring refresh.")

    except Exception as e:
        logger.error(f"Failed to refresh monitoring: {e}", exc_info=True)
        raise e

    return {
        'statusCode': 200,
        'body': json.dumps('Monitoring refresh initiated successfully.')
    }
