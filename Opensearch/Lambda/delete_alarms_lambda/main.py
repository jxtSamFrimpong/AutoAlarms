import os
import json
import logging
import boto3
import urllib.request
import urllib.error
import traceback
from datetime import datetime

# Set up logging
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load the Teams webhook URL from environment variables
TEAMS_WEBHOOK_URL = os.environ.get('TEAMS_WEBHOOK_URL')

# Custom JSON encoder to handle non-serializable types like datetime
def json_encoder(obj):
    if isinstance(obj, datetime):
        # Convert datetime objects to ISO 8601 strings
        return obj.isoformat()
    raise TypeError(f'Object of type {obj.__class__.__name__} is not JSON serializable')

def send_to_teams(message: str, domain_name: str, alarm_names_list: list):
    """
    Sends an Adaptive Card message to a Microsoft Teams channel using a webhook.
    This version now makes an API call for each alarm to get its full configuration
    before sending the notification.
    """
    if not TEAMS_WEBHOOK_URL:
        logger.warning("TEAMS_WEBHOOK_URL not set. Skipping Teams notification.")
        return

    # Initialize CloudWatch client here to be used in the function
    cloudwatch_client = boto3.client('cloudwatch')
    
    # This will be the body of the Adaptive Card
    card_body = [
        {
            "type": "TextBlock",
            "text": "⚠️ CloudWatch Alarms Deletion Alert ⚠️",
            "size": "Medium",
            "weight": "Bolder",
            "color": "Warning"
        },
        {
            "type": "TextBlock",
            "text": f"The following CloudWatch alarms for OpenSearch domain **`{domain_name}`** are about to be deleted. This action was triggered by a domain deletion event.",
            "wrap": True
        }
    ]

    # Iterate through the alarm names, fetch their details, and build the card
    for alarm_name in alarm_names_list:
        try:
            # Get the full alarm configuration from AWS
            response = cloudwatch_client.describe_alarms(AlarmNames=[alarm_name])
            if not response['MetricAlarms']:
                logger.warning(f"Could not find alarm details for alarm: {alarm_name}")
                continue
            
            alarm = response['MetricAlarms'][0]

            # Initialize all values to 'N/A'
            metric_name = 'N/A'
            namespace = 'N/A'
            statistic = 'N/A'
            threshold = alarm.get('Threshold', 'N/A')
            comparison_operator = alarm.get('ComparisonOperator', 'N/A')
            evaluation_periods = alarm.get('EvaluationPeriods', 'N/A')
            datapoints_to_alarm = alarm.get('DatapointsToAlarm', 'N/A')
            dimensions_data = []

            # Get metric details from the top-level fields if available
            if 'MetricName' in alarm:
                metric_name = alarm['MetricName']
                namespace = alarm['Namespace']
                statistic = alarm['Statistic']
                dimensions_data = alarm.get('Dimensions', [])
            # Otherwise, get them from the nested MetricDataQuery structure
            elif 'Metrics' in alarm:
                # Find the first metric stat that contains a Metric
                metric_stat_query = next((mq for mq in alarm['Metrics'] if 'MetricStat' in mq and 'Metric' in mq['MetricStat']), None)
                if metric_stat_query:
                    metric_data = metric_stat_query['MetricStat']['Metric']
                    metric_name = metric_data.get('MetricName', 'N/A')
                    namespace = metric_data.get('Namespace', 'N/A')
                    statistic = metric_stat_query['MetricStat'].get('Stat', 'N/A')
                    dimensions_data = metric_data.get('Dimensions', [])
            
            # Dump the dimensions to a JSON string for display
            dimensions = json.dumps(dimensions_data, indent=2, default=json_encoder)

            # Add a separator
            card_body.append({"type": "FactSet", "facts": [{"title": "", "value": "---"}]})

            # Add the alarm details as a new FactSet
            card_body.append({
                "type": "TextBlock",
                "text": f"**Alarm:** `{alarm_name}`",
                "wrap": True,
                "weight": "Bolder",
                "size": "Medium"
            })
            card_body.append({
                "type": "FactSet",
                "facts": [
                    {"title": "Metric:", "value": f"`{metric_name}`"},
                    {"title": "Namespace:", "value": f"`{namespace}`"},
                    {"title": "Statistic:", "value": f"`{statistic}`"},
                    {"title": "Threshold:", "value": f"`{threshold}`"},
                    {"title": "Operator:", "value": f"`{comparison_operator}`"},
                    {"title": "Eval Periods:", "value": f"`{evaluation_periods}`"},
                    {"title": "Datapoints:", "value": f"`{datapoints_to_alarm}`"}
                ]
            })

            # Add the dimensions as a JSON code block for better readability
            card_body.append({
                "type": "TextBlock",
                "text": "Dimensions:",
                "weight": "Bolder",
                "isSubtle": True,
                "spacing": "Medium"
            })
            card_body.append({
                "type": "TextBlock",
                "text": f"```json\n{dimensions}\n```",
                "wrap": True,
                "fontType": "Monospace"
            })
            
        except Exception as e:
            logger.error(f"Failed to get details for alarm {alarm_name}. Error: {e}")
            card_body.append({
                "type": "TextBlock",
                "text": f"Error: Could not retrieve details for alarm `{alarm_name}`.",
                "color": "Attention"
            })

    # Construct the final Adaptive Card payload
    adaptive_card = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.2",
                    "body": card_body
                }
            }
        ]
    }
    
    # Encode the message to JSON and then to bytes using the custom encoder
    data = json.dumps(adaptive_card, default=json_encoder).encode('utf-8')
    logger.info("Sending Adaptive Card payload to Teams: %s", data.decode('utf-8'))

    # Create a request object with the webhook URL, data, and headers
    req = urllib.request.Request(
        url=TEAMS_WEBHOOK_URL,
        data=data,
        headers={'Content-Type': 'application/json'}
    )

    try:
        with urllib.request.urlopen(req) as response:
            response_body = response.read().decode('utf-8')
            logger.info("Successfully sent notification to Teams. Response: %s", response_body)
    except urllib.error.HTTPError as e:
        logger.error("HTTP Error sending message to Teams. Code: %s, Body: %s", e.code, e.read().decode('utf-8'))
        # Log the full traceback for more detailed debugging
        logger.error(traceback.format_exc())
    except urllib.error.URLError as e:
        logger.error("URL Error sending message to Teams: %s. Reason: %s", e, e.reason)
        logger.error(traceback.format_exc())
    except Exception as e:
        logger.error("An unexpected error occurred while sending to Teams: %s", e)
        logger.error(traceback.format_exc())

def _has_domain_dimension(alarm, domain_name):
    """
    Checks an alarm object for a matching 'DomainName' dimension.
    This function explicitly looks in the two known locations for the dimension.
    """
    # Check top-level dimensions
    if 'Dimensions' in alarm:
        for dimension in alarm['Dimensions']:
            if dimension.get('Name') == 'DomainName' and dimension.get('Value') == domain_name:
                return True

    # Check dimensions in a MetricDataQuery (nested in 'Metrics' -> 'MetricStat' -> 'Metric')
    if 'Metrics' in alarm:
        for metric_query in alarm['Metrics']:
            if 'MetricStat' in metric_query and 'Metric' in metric_query['MetricStat'] and 'Dimensions' in metric_query['MetricStat']['Metric']:
                for dimension in metric_query['MetricStat']['Metric']['Dimensions']:
                    if dimension.get('Name') == 'DomainName' and dimension.get('Value') == domain_name:
                        return True
    return False

def lambda_handler(event, context):
    """
    Lambda handler to delete CloudWatch alarms for a given OpenSearch domain.
    This function finds and deletes all alarms where the 'DomainName' dimension
    matches the domain name provided in the event. Before deletion, it sends a
    notification to a Microsoft Teams channel.
    """
    if not TEAMS_WEBHOOK_URL:
        logger.error("TEAMS_WEBHOOK_URL environment variable is not set. Cannot send notifications to Teams.")
        # Raise a ValueError to make the failure more explicit in CloudWatch logs
        raise ValueError("TEAMS_WEBHOOK_URL environment variable is not set.")

    logger.info("Received event: %s", json.dumps(event, default=json_encoder))

    try:
        domain_name = event.get('domainName')
        if not domain_name:
            raise ValueError("Event payload is missing 'domainName'.")

        logger.info("Starting alarm deletion process for domain: %s", domain_name)
        
        cloudwatch_client = boto3.client('cloudwatch')
        
        alarms_to_delete = []
        paginator = cloudwatch_client.get_paginator('describe_alarms')
        pages = paginator.paginate(
            AlarmTypes=['MetricAlarm']
        )

        for page in pages:
            for alarm in page['MetricAlarms']:
                if _has_domain_dimension(alarm, domain_name):
                    alarms_to_delete.append(alarm)
        
        if not alarms_to_delete:
            logger.info("No alarms found to delete for domain: %s", domain_name)
            
            # Send a notification that no alarms were found for the deleted domain.
            send_to_teams(f"No alarms found for OpenSearch domain '{domain_name}' during deletion event.", domain_name, [])
            
            return {
                'statusCode': 200,
                'body': json.dumps(f'No alarms found for domain: {domain_name}', default=json_encoder)
            }

        # Extract just the alarm names for the delete_alarms API call and the Teams message
        alarm_names_to_delete = [alarm['AlarmName'] for alarm in alarms_to_delete]

        # Send the Teams message by fetching the full alarm payload
        send_to_teams("Alarms for domain are being deleted.", domain_name, alarm_names_to_delete)

        logger.info("Found alarms to delete: %s", json.dumps(alarm_names_to_delete))
        
        # Delete the alarms in batches of 100
        for i in range(0, len(alarm_names_to_delete), 100):
            batch = alarm_names_to_delete[i:i + 100]
            cloudwatch_client.delete_alarms(AlarmNames=batch)
            logger.info("Successfully deleted a batch of alarms.")
        
        logger.info("Successfully deleted all alarms for domain: %s", domain_name)
        
        return {
            'statusCode': 200,
            'body': json.dumps(f'Successfully deleted alarms for domain: {domain_name}', default=json_encoder)
        }

    except ValueError as ve:
        logger.error("Validation Error: %s", ve)
        return {
            'statusCode': 400,
            'body': json.dumps(str(ve), default=json_encoder)
        }

    except Exception as e:
        logger.error("An unexpected error occurred: %s", e, exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps(f'An unexpected error occurred: {e}', default=json_encoder)
        }
