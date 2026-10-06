import os
import json
import logging
import requests

# Set up logging for the notifier class
logger = logging.getLogger(__name__)

class Notifier:
    """
    A class to send notifications to various platforms (Slack, MS Teams, Discord).
    The platform and webhook URL are configured via environment variables.
    """
    def __init__(self):
        # Get the webhook URL and notification platform from environment variables
        self.webhook_url = os.environ.get('NOTIFICATION_WEBHOOK_URL')
        self.platform = os.environ.get('NOTIFICATION_PLATFORM')

        # Log a warning if configuration is missing, but don't fail immediately
        if not self.webhook_url or not self.platform:
            logger.warning("Notification is not configured. Please set NOTIFICATION_WEBHOOK_URL and NOTIFICATION_PLATFORM environment variables.")

    def _send_slack_message(self, message):
        """Sends a message to a Slack webhook."""
        payload = {
            "text": message
        }
        return requests.post(self.webhook_url, data=json.dumps(payload), headers={'Content-Type': 'application/json'})

    def _send_msteams_message(self, message):
        """Sends a message to an MS Teams webhook."""
        payload = {
            "text": message,
            "themeColor": "0072C6"
        }
        return requests.post(self.webhook_url, data=json.dumps(payload), headers={'Content-Type': 'application/json'})

    def _send_discord_message(self, message):
        """Sends a message to a Discord webhook."""
        payload = {
            "content": message
        }
        return requests.post(self.webhook_url, data=json.dumps(payload), headers={'Content-Type': 'application/json'})

    def send_notification(self, message):
        """
        Sends a notification to the configured platform.
        Returns True on success, False on failure.
        """
        if not self.webhook_url or not self.platform:
            logger.info("Notification skipped: webhook URL or platform is not configured.")
            return False

        try:
            response = None
            if self.platform.lower() == 'slack':
                response = self._send_slack_message(message)
            elif self.platform.lower() == 'msteams':
                response = self._send_msteams_message(message)
            elif self.platform.lower() == 'discord':
                response = self._send_discord_message(message)
            else:
                logger.error(f"Unknown notification platform specified: {self.platform}. Supported platforms are: slack, msteams, discord.")
                return False

            response.raise_for_status()  # Raise an exception for HTTP errors
            logger.info(f"Successfully sent notification to {self.platform}.")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send notification to {self.platform}: {e}")
            return False

