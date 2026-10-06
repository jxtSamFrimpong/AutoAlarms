import os
import json
from notifier import TeamsNotifier
from utils import parse_event

def handler(event, context):
    """
    Main Lambda handler function.
    """
    print(f"Received event: {json.dumps(event)}")

    webhook_url = os.environ.get("TEAMS_WEBHOOK_URL")
    platform = os.environ.get("NOTIFICATION_PLATFORM")

    if not webhook_url or not platform:
        print("Webhook URL or platform environment variables are not set.")
        return

    # Parse the event to extract relevant information
    alarm_info = parse_event(event)

    if not alarm_info:
        print("Failed to parse event data.")
        return
    
    if alarm_info["user_agent"] == "autoscaling.amazonaws.com":
        return {
            "message": "successfully skipped autoscaling alarm"
        }

    # Create the appropriate notifier instance
    notifier = create_notifier(platform, webhook_url)
    if not notifier:
        print(f"Unsupported notification platform: {platform}")
        return

    try:
        notifier.send_notification(alarm_info)
        print("Notification sent successfully.")
    except Exception as e:
        print(f"Error sending notification: {e}")

def create_notifier(platform, webhook_url):
    """
    Factory function to create the correct notifier instance.
    """
    if platform.lower() == "teams":
        return TeamsNotifier(webhook_url)
    # Add other platforms here in the future
    # elif platform.lower() == "slack":
    #     return SlackNotifier(webhook_url)
    return None