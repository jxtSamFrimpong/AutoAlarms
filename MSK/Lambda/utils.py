# utils.py
import json
import logging
import os
import time
import traceback
import urllib.error
import urllib.request
from datetime import datetime
from functools import wraps
from typing import Any, Dict, List

import boto3
from botocore.exceptions import ClientError  # Only import ClientError

# --- Setup Logging and Environment Variables ---
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

TEAMS_WEBHOOK_URL = os.environ.get('TEAMS_WEBHOOK_URL')

# --- Custom JSON Encoder for datetime objects ---
def json_encoder(obj):
    """Custom JSON encoder to handle non-serializable types like datetime."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f'Object of type {obj.__class__.__name__} is not JSON serializable')

# --- Retry Decorator with Exponential Backoff ---
def retry_with_backoff(retries=3, delay=1, backoff=2):
    """
    A decorator to retry a function with exponential backoff on specific exceptions.
    Handles AWS throttling exceptions properly.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay  # Use local variable to avoid modifying the outer delay
            for attempt in range(retries):
                try:
                    return func(*args, **kwargs)
                except ClientError as e:
                    error_code = e.response.get('Error', {}).get('Code', '')
                    
                    # Check if the error is a throttling error
                    throttling_errors = [
                        'ThrottlingException',
                        'TooManyRequestsException',
                        'RequestLimitExceeded',
                        'Throttling',
                        'ServiceUnavailable',
                        'SlowDown'
                    ]
                    
                    if error_code in throttling_errors:
                        if attempt < retries - 1:  # Don't sleep on the last attempt
                            logger.warning(f"Throttling error ({error_code}) encountered on attempt {attempt + 1}/{retries}. "
                                         f"Retrying in {current_delay} seconds...")
                            time.sleep(current_delay)
                            current_delay *= backoff
                        else:
                            logger.error(f"Function {func.__name__} failed after {retries} attempts due to throttling.")
                            raise e
                    else:
                        # Non-throttling ClientError, don't retry
                        logger.error(f"Non-throttling ClientError in {func.__name__}: {error_code} - {e}")
                        raise e
                except Exception as e:
                    logger.error(f"Unexpected error in {func.__name__}: {type(e).__name__} - {e}")
                    raise e
            
            # This should not be reached due to the logic above, but keeping for safety
            logger.error(f"Function {func.__name__} failed after {retries} attempts.")
            return None
        return wrapper
    return decorator

# --- Helper function to check if an exception is retriable ---
def is_retriable_error(exception):
    """
    Check if an exception is retriable (throttling or temporary service errors).
    """
    if isinstance(exception, ClientError):
        error_code = exception.response.get('Error', {}).get('Code', '')
        retriable_errors = [
            'ThrottlingException',
            'TooManyRequestsException',
            'RequestLimitExceeded',
            'Throttling',
            'ServiceUnavailable',
            'SlowDown',
            'InternalFailure',
            'ServiceException'
        ]
        return error_code in retriable_errors
    return False

# --- MS Teams Notification Function ---
def send_to_teams(message_title: str, message_body: str, alarm_names_list: List[str]):
    """
    Sends an Adaptive Card message to a Microsoft Teams channel using a webhook.
    This is an adaptation of your provided `main.py` code.
    """
    if not TEAMS_WEBHOOK_URL:
        logger.warning("TEAMS_WEBHOOK_URL not set. Skipping Teams notification.")
        return
    
    try:
        _send_teams_message(message_title, message_body, alarm_names_list)
    except Exception as e:
        logger.error(f"Failed to send Teams notification: {e}")
        logger.error("Teams notification failure will not stop the main process.")

@retry_with_backoff(retries=3, delay=2, backoff=2)
def _send_teams_message(message_title: str, message_body: str, alarm_names_list: List[str]):
    """
    Internal function that actually sends the Teams message with retry logic.
    """
    cloudwatch_client = boto3.client('cloudwatch')
    
    card_body = [
        {
            "type": "TextBlock",
            "text": f"⚠️ MSK CloudWatch Alarms Deletion Alert ⚠️",
            "size": "Medium",
            "weight": "Bolder",
            "color": "Warning"
        },
        {
            "type": "TextBlock",
            "text": message_title,
            "wrap": True
        }
    ]

    for alarm_name in alarm_names_list:
        try:
            # This call will be retried automatically if it encounters throttling
            response = describe_alarm_with_retry(cloudwatch_client, alarm_name)
            if not response or not response.get('MetricAlarms'):
                logger.warning(f"Could not find alarm details for alarm: {alarm_name}")
                continue
            
            alarm = response['MetricAlarms'][0]
            metric_name = alarm.get('MetricName', 'N/A')
            namespace = alarm.get('Namespace', 'N/A')
            statistic = alarm.get('Statistic', 'N/A')
            threshold = alarm.get('Threshold', 'N/A')
            comparison_operator = alarm.get('ComparisonOperator', 'N/A')
            evaluation_periods = alarm.get('EvaluationPeriods', 'N/A')
            datapoints_to_alarm = alarm.get('DatapointsToAlarm', 'N/A')
            dimensions_data = alarm.get('Dimensions', [])
            
            if not metric_name and 'Metrics' in alarm:
                for metric_query in alarm['Metrics']:
                    if metric_query['Id'] == 'e1':
                        metric_name = metric_query['Label']
                        break
                metric_stat_query = next((mq for mq in alarm['Metrics'] if 'MetricStat' in mq), None)
                if metric_stat_query:
                    metric_data = metric_stat_query['MetricStat']['Metric']
                    namespace = metric_data.get('Namespace', 'N/A')
                    statistic = metric_stat_query['MetricStat'].get('Stat', 'N/A')
                    dimensions_data = metric_data.get('Dimensions', [])

            dimensions = json.dumps(dimensions_data, indent=2, default=json_encoder)

            card_body.append({"type": "FactSet", "facts": [{"title": "", "value": "---"}]})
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
    
    data = json.dumps(adaptive_card, default=json_encoder).encode('utf-8')
    logger.info("Sending Adaptive Card payload to Teams...")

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
        error_body = e.read().decode('utf-8')
        logger.error("HTTP Error sending message to Teams. Code: %s, Body: %s", e.code, error_body)
        
        # Check for specific Teams webhook issues
        if e.code == 400 and 'WorkflowTriggerIsNotEnabled' in error_body:
            logger.warning("Teams webhook workflow is disabled or deleted. This is a configuration issue.")
            logger.warning("Please update the TEAMS_WEBHOOK_URL environment variable with a valid webhook.")
            # Don't re-raise for webhook configuration issues
            return
        elif e.code == 400 and 'Deleted' in error_body:
            logger.warning("Teams webhook endpoint appears to be deleted. Skipping notification.")
            # Don't re-raise for deleted webhooks
            return
        
        logger.error(traceback.format_exc())
        raise
    except urllib.error.URLError as e:
        logger.error("URL Error sending message to Teams: %s. Reason: %s", e, e.reason)
        logger.error(traceback.format_exc())
        raise
    except Exception as e:
        logger.error("An unexpected error occurred while sending to Teams: %s", e)
        logger.error(traceback.format_exc())
        raise

# --- Helper function to describe alarms with retry ---
@retry_with_backoff(retries=5, delay=1, backoff=2)
def describe_alarm_with_retry(cloudwatch_client, alarm_name):
    """
    Describe CloudWatch alarm with built-in retry logic for throttling.
    """
    try:
        return cloudwatch_client.describe_alarms(AlarmNames=[alarm_name])
    except ClientError as e:
        logger.error(f"Error describing alarm {alarm_name}: {e}")
        raise