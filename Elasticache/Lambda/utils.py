# File: elasticache_alarm_system/utils.py

import json
import logging
import os
from urllib.request import Request, urlopen
from urllib.error import URLError

# Set up centralized logging
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class Notifier:
    """
    A class to send notifications to an MS Teams webhook using urllib.
    """
    def __init__(self):
        self.webhook_url = os.environ.get('TEAMS_WEBHOOK_URL')
        if not self.webhook_url:
            logger.warning("MS Teams webhook URL is not configured. Please set TEAMS_WEBHOOK_URL environment variable.")

    def send_msteams_message(self, message):
        """Sends a message to an MS Teams webhook."""
        if not self.webhook_url:
            logger.info("Notification skipped: MS Teams webhook URL is not configured.")
            return False

        payload = {
            "text": message,
            "themeColor": "0072C6"
        }
        
        headers = {
            'Content-Type': 'application/json'
        }
        
        req = Request(self.webhook_url, data=json.dumps(payload).encode('utf-8'), headers=headers)
        
        try:
            with urlopen(req) as response:
                response.read() # Read response to close the connection
                logger.info("Successfully sent notification to MS Teams.")
                return True
        except URLError as e:
            logger.error(f"Failed to send notification to MS Teams: {e.reason}")
            return False
        except Exception as e:
            logger.error(f"An unexpected error occurred while sending notification: {e}")
            return False
